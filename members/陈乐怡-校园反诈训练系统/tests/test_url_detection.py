"""钓鱼链接 / 仿冒域名检测：服务与路由测试。"""
import pytest

from services.url_detection_service import (
    detect_url,
    levenshtein,
    registrable_domain,
    skeleton,
)


class TestUrlHelpers:
    def test_registrable_domain(self):
        assert registrable_domain("ehall.jnu.edu.cn") == "jnu.edu.cn"
        assert registrable_domain("weixin.qq.com") == "qq.com"
        assert registrable_domain("a.b.evil.xyz") == "evil.xyz"
        assert registrable_domain("sub.example.com.cn") == "example.com.cn"

    def test_levenshtein_and_skeleton(self):
        assert levenshtein("alipay", "alipay") == 0
        assert levenshtein("a1ipay", "alipay") == 1
        assert skeleton("a1ipay") == "alipay"
        assert skeleton("weixin-login") == "weixinlogin"
        assert skeleton("rnicrosoft") == "microsoft"


class TestUrlDetection:
    def test_official_domain_is_safe(self):
        result = detect_url("https://ehall.jnu.edu.cn/login")
        assert result["is_official"] is True
        assert result["official_brand"] == "暨南大学"
        assert result["similar_brand"] is None
        assert result["risk_score"] < 20
        assert result["level"] == "安全"
        assert "HTTPS" in result["safe_signals"][0] or "官方域名" in result["safe_signals"][0]

    def test_lookalike_campus_domain_is_high_risk(self):
        result = detect_url("http://jnu-edu.top/login")
        assert result["level"] == "高危"
        assert result["risk_score"] >= 70
        assert result["similar_brand"]["brand"] == "暨南大学"
        assert result["similar_brand"]["official"] == "jnu.edu.cn"
        keys = {item["key"] for item in result["features"]}
        assert "brand_impersonation" in keys
        assert "suspicious_tld" in keys
        assert "credential_keywords" in keys
        assert result["advice"]

    def test_official_domain_in_subdomain(self):
        result = detect_url("http://jnu.edu.cn.evil.xyz/login")
        assert result["similar_brand"]["reason"] == "official_in_subdomain"
        assert result["level"] == "高危"

    def test_wechat_phishing_link(self):
        result = detect_url("http://weixin-login.xyz/verify?url=http://evil.cn")
        assert result["level"] == "高危"
        keys = {item["key"] for item in result["features"]}
        assert "brand_impersonation" in keys
        assert "redirect_param" in keys
        assert "compound_risk" in keys
        assert result["similar_brand"]["brand"] == "微信"

    def test_homoglyph_bank_domain(self):
        result = detect_url("https://a1ipay.com/login")
        assert result["similar_brand"]["brand"] == "支付宝"
        assert result["similar_brand"]["reason"] == "typosquatting"
        assert result["level"] == "高危"

    def test_ip_and_nonstandard_port(self):
        result = detect_url("http://192.168.1.20:8080/bank/login")
        keys = {item["key"] for item in result["features"]}
        assert "ip_host" in keys
        assert "nonstandard_port" in keys
        assert "http_no_tls" in keys
        assert result["level"] == "高危"

    def test_short_link_and_punycode(self):
        short = detect_url("http://t.cn/A6xYzAbc")
        assert "shortener" in {item["key"] for item in short["features"]}
        assert short["level"] in ("低危", "中危")
        puny = detect_url("http://xn--jnu-xxx.top/")
        assert "punycode" in {item["key"] for item in puny["features"]}

    def test_at_symbol_confusion(self):
        result = detect_url("http://jnu.edu.cn@evil.xyz/login")
        keys = {item["key"] for item in result["features"]}
        assert "at_symbol" in keys
        assert result["host"] == "evil.xyz"
        assert result["level"] == "高危"

    def test_plain_domain_without_scheme(self):
        result = detect_url("jnu.edu.cn")
        assert result["is_official"] is True
        assert result["scheme"] == "http"
        assert result["level"] == "安全"

    @pytest.mark.parametrize(
        "value, message",
        [
            ("   ", "请输入"),
            ("x" * 2049, "2048"),
            ("hello world", "无法解析"),
            ("http://a.com:abc", "无法解析"),
        ],
    )
    def test_invalid_input(self, value, message):
        with pytest.raises(ValueError, match=message):
            detect_url(value)


class TestUrlRoutes:
    def test_url_lab_page_and_permissions(self, client, login):
        assert client.get("/url-lab").status_code == 302
        login()
        page = client.get("/url-lab")
        html = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "钓鱼链接检测实验室" in html
        assert 'id="urlText"' in html

    def test_url_detect_api(self, client, login):
        login()
        response = client.post("/api/url/detect", json={"url": "http://jnu-edu.top/login"})
        data = response.get_json()
        assert response.status_code == 200
        assert data["level"] == "高危"
        assert data["similar_brand"]["brand"] == "暨南大学"

    def test_url_detect_api_rejects_invalid(self, client, login):
        login()
        response = client.post("/api/url/detect", json={"url": "not a url"})
        assert response.status_code == 400
        assert "无法解析" in response.get_json()["error"]
