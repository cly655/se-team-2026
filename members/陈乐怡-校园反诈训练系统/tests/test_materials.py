"""素材共创工坊：上传解析、自动标签、审核、检索与素材包测试。"""
import base64
import io
import os
import zipfile

import pytest

from services.auth_service import register
from services.materials_service import (
    MaterialError,
    build_material_pack,
    extract_keywords,
    get_material,
    guess_category,
    list_materials,
    list_my_materials,
    list_pending_materials,
    review_material,
    submit_material,
)

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAFgwJ/lHjJ0wAAAABJRU5ErkJggg=="
)


def uid(db, username):
    return db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]


def make_student(db, username="creator", real_name="素材同学"):
    return register(db, username, "Passw0rd", real_name)


def make_docx(text="防范刷单返利诈骗，先垫付本金的兼职都是诈骗"):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>",
        )
    return buffer.getvalue()


class TestMaterialHelpers:
    def test_guess_category_and_keywords(self):
        assert guess_category("高薪兼职先垫付本金完成刷单任务返利") == "刷单返利"
        assert guess_category("今天下午社团开会") == "通用反诈"
        keywords = extract_keywords("冒充客服退款理赔，要求提供验证码和屏幕共享", "海报、迎新")
        assert "海报" in keywords and "迎新" in keywords
        assert any(kw in ("客服", "退款", "理赔", "验证码") for kw in keywords)
        assert len(keywords) <= 10


class TestMaterialSubmit:
    def test_text_material_auto_category_and_keywords(self, db, tmp_path):
        student_id = make_student(db)
        material_id = submit_material(
            db,
            student_id,
            "刷单返利海报文案",
            "凡是要求先垫付本金的兼职刷单都是诈骗，不要转账，不要交保证金。",
            upload_dir=str(tmp_path),
        )
        item = get_material(db, material_id)
        assert item["kind"] == "text"
        assert item["status"] == "pending"
        assert item["category"] == "刷单返利"
        assert item["filename"] is None
        assert "刷单" in item["keywords"] or "垫付" in item["keywords"]
        assert item["uploader_name"] == "素材同学"

    @pytest.mark.parametrize(
        "kwargs, message",
        [
            ({"title": " "}, "标题不能为空"),
            ({"title": "素" * 61}, "不能超过 60"),
            ({"title": "海报", "content": "文" * 2001}, "不能超过 2000"),
            ({"title": "海报"}, "请上传素材文件或填写文案内容"),
            ({"title": "海报", "content": "文案", "category": "不存在"}, "分类不合法"),
        ],
    )
    def test_submit_validation(self, db, tmp_path, kwargs, message):
        student_id = make_student(db)
        with pytest.raises(MaterialError, match=message):
            submit_material(db, student_id, upload_dir=str(tmp_path), **kwargs)

    def test_image_material_extracts_dimensions_and_tags(self, db, tmp_path):
        student_id = make_student(db)
        material_id = submit_material(
            db,
            student_id,
            "迎新反诈海报",
            content="警惕冒充客服退款诈骗，不提供验证码。",
            tags="海报, 配图",
            filename="poster.png",
            file_bytes=PNG_BYTES,
            upload_dir=str(tmp_path),
        )
        item = get_material(db, material_id)
        assert item["kind"] == "image"
        assert item["category"] == "冒充客服"
        assert item["meta"]["width"] == 1 and item["meta"]["height"] == 1
        assert item["meta"]["has_alpha"] is True
        assert item["size"] == len(PNG_BYTES)
        assert item["original_name"] == "poster.png"
        assert "海报" in item["keywords"] and "配图" in item["keywords"]
        assert os.path.exists(os.path.join(str(tmp_path), item["filename"]))

    @pytest.mark.parametrize(
        "filename, data, message",
        [
            ("evil.exe", b"MZ123", "仅支持图片"),
            ("noext", b"data", "仅支持图片"),
            ("fake.png", b"not an image", "内容与扩展名不符"),
            ("wrong.png", b"GIF89a" + b"\x00" * 20, "内容与扩展名不符"),
            ("poster.png", b"", "文件为空"),
            ("big.png", b"\x89PNG\r\n\x1a\n" + b"0" * (5 * 1024 * 1024), "不能超过 5MB"),
        ],
    )
    def test_file_validation(self, db, tmp_path, filename, data, message):
        student_id = make_student(db)
        with pytest.raises(MaterialError, match=message):
            submit_material(
                db,
                student_id,
                "海报",
                filename=filename,
                file_bytes=data,
                upload_dir=str(tmp_path),
            )

    def test_docx_text_extraction(self, db, tmp_path):
        student_id = make_student(db)
        material_id = submit_material(
            db,
            student_id,
            "反诈主题班会材料",
            filename="lesson.docx",
            file_bytes=make_docx(),
            upload_dir=str(tmp_path),
        )
        item = get_material(db, material_id)
        assert item["kind"] == "doc"
        assert "防范刷单返利诈骗" in item["extracted_text"]
        assert item["category"] == "刷单返利"
        assert any(kw in ("刷单", "返利", "垫付") for kw in item["keywords"])

    def test_invalid_docx_rejected(self, db, tmp_path):
        student_id = make_student(db)
        with pytest.raises(MaterialError, match="无法解析"):
            submit_material(
                db,
                student_id,
                "坏文档",
                filename="bad.docx",
                file_bytes=b"not a zip file",
                upload_dir=str(tmp_path),
            )


class TestMaterialReviewAndPack:
    def test_review_filters_and_permissions(self, db, tmp_path):
        author = make_student(db)
        teacher = uid(db, "teacher02")
        first = submit_material(
            db, author, "刷单海报", "刷单返利先垫付本金都是诈骗", tags="海报", upload_dir=str(tmp_path)
        )
        second = submit_material(
            db, author, "公检法文案", "公检法不会电话办案，没有安全账户", tags="文案", upload_dir=str(tmp_path)
        )
        with pytest.raises(MaterialError, match="只有教师或管理员"):
            review_material(db, first, author, "student", "approve")
        with pytest.raises(MaterialError, match="操作不合法"):
            review_material(db, first, teacher, "teacher", "unknown")
        assert review_material(db, first, teacher, "teacher", "approve", "适合招新") == "approved"
        with pytest.raises(MaterialError, match="已处理"):
            review_material(db, first, teacher, "teacher", "reject")
        assert review_material(db, second, teacher, "teacher", "reject", "文案需修改") == "rejected"
        assert len(list_materials(db, "approved")) == 1
        assert [c["title"] for c in list_materials(db, "approved", category="刷单返利")] == ["刷单海报"]
        assert [c["title"] for c in list_materials(db, "approved", tag="海报")] == ["刷单海报"]
        assert list_materials(db, "approved", tag="文案") == []
        assert [c["title"] for c in list_materials(db, "approved", keyword="垫付")] == ["刷单海报"]
        assert list_materials(db, "approved", keyword="公检法") == []
        assert len(list_my_materials(db, author)) == 2
        assert list_pending_materials(db) == []

    def test_pack_contains_manifest_copy_and_files(self, db, tmp_path):
        author = make_student(db)
        teacher = uid(db, "teacher02")
        image_id = submit_material(
            db, author, "反诈海报", tags="海报", filename="poster.png",
            file_bytes=PNG_BYTES, upload_dir=str(tmp_path),
        )
        text_id = submit_material(
            db, author, "刷单文案", "凡是先垫付本金的兼职刷单都是诈骗，不要转账。",
            tags="文案", upload_dir=str(tmp_path),
        )
        review_material(db, image_id, teacher, "teacher", "approve")
        review_material(db, text_id, teacher, "teacher", "approve")
        payload, count = build_material_pack(db, str(tmp_path))
        assert count == 2
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            names = archive.namelist()
            assert "manifest.md" in names
            assert "文案合集.txt" in names
            assert any(name.startswith("files/") and name.endswith("poster.png") for name in names)
            manifest = archive.read("manifest.md").decode("utf-8")
            assert "反诈海报" in manifest and "刷单文案" in manifest
            copy_text = archive.read("文案合集.txt").decode("utf-8")
            assert "凡是先垫付本金的兼职刷单都是诈骗" in copy_text
        payload2, count2 = build_material_pack(db, str(tmp_path), category="刷单返利")
        assert count2 == 1
        with pytest.raises(MaterialError, match="没有可打包"):
            build_material_pack(db, str(tmp_path), category="虚假中奖")


class TestMaterialRoutes:
    def test_gallery_requires_login_and_renders(self, client, login):
        assert client.get("/materials").status_code == 302
        login("2024102099", "Student@123")
        page = client.get("/materials")
        html = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "素材共创工坊" in html
        assert 'enctype="multipart/form-data"' in html

    def test_upload_review_visibility_download_and_pack(self, client, db, login):
        make_student(db)
        login("creator", "Passw0rd")
        response = client.post(
            "/materials/submit",
            data={
                "title": "迎新反诈海报",
                "content": "警惕冒充客服退款诈骗，不要提供验证码。",
                "tags": "海报 迎新",
                "file": (io.BytesIO(PNG_BYTES), "welcome.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        text = response.get_data(as_text=True)
        assert "素材已提交" in text
        row = db.execute("SELECT * FROM materials ORDER BY id DESC").fetchone()
        assert row["status"] == "pending"
        material_id = row["id"]
        assert client.get(f"/materials/{material_id}/file").status_code == 200

        # 其他学生看不到待审核素材
        client.get("/auth/logout")
        login("student01", "Student@123")
        assert client.get(f"/materials/{material_id}/file").status_code == 403
        assert "迎新反诈海报" not in client.get("/materials").get_data(as_text=True)
        assert client.get("/admin/materials").status_code == 403

        # 教师审核通过
        client.get("/auth/logout")
        login("teacher02", "Teacher@123")
        page = client.get("/admin/materials")
        html = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "素材审核" in html and "迎新反诈海报" in html
        response = client.post(
            "/admin/materials",
            data={"material_id": str(material_id), "decision": "approve", "note": "适合迎新活动"},
            follow_redirects=True,
        )
        assert "素材已通过审核" in response.get_data(as_text=True)

        # 审核通过后所有学生可见、可下载、可打包
        client.get("/auth/logout")
        login("student01", "Student@123")
        gallery = client.get("/materials").get_data(as_text=True)
        assert "迎新反诈海报" in gallery
        assert "查看原图" in gallery
        assert 'id="imgLightbox"' in gallery
        assert 'target="_blank"' not in gallery
        assert client.get(f"/materials/{material_id}/file").status_code == 200
        download = client.get(f"/materials/{material_id}/download")
        assert download.status_code == 200
        assert "attachment" in download.headers.get("Content-Disposition", "")
        pack = client.get("/materials/pack")
        assert pack.status_code == 200
        assert pack.mimetype == "application/zip"
        with zipfile.ZipFile(io.BytesIO(pack.data)) as archive:
            assert "manifest.md" in archive.namelist()

    def test_pack_without_matches_flashes(self, client, login):
        login("2024102099", "Student@123")
        response = client.get("/materials/pack?category=不存在", follow_redirects=True)
        assert response.status_code == 200
        assert "没有可打包" in response.get_data(as_text=True)


class TestMaterialGroupsAndStudio:
    def test_group_validation_and_auto_detection(self, db, tmp_path):
        author = make_student(db)
        with pytest.raises(MaterialError, match="分组不合法"):
            submit_material(db, author, "海报", content="文案", group_name="不存在的分组", upload_dir=str(tmp_path))
        text_item = get_material(db, submit_material(db, author, "文案素材", content="不转账不透露验证码", group_name="文案"))
        assert text_item["group_name"] == "文案"
        image_item = get_material(
            db,
            submit_material(
                db, author, "海报作品", content="反诈海报", filename="a.png",
                file_bytes=PNG_BYTES, upload_dir=str(tmp_path), group_name="海报",
            ),
        )
        assert image_item["group_name"] == "海报"
        assert "has_alpha" in image_item["meta"]
        auto_item = get_material(
            db,
            submit_material(
                db, author, "自动分组图", content="反诈", filename="b.png",
                file_bytes=PNG_BYTES, upload_dir=str(tmp_path),
            ),
        )
        expected = "素材" if auto_item["meta"]["has_alpha"] else "海报"
        assert auto_item["group_name"] == expected

    def test_list_and_pack_filter_by_group(self, db, tmp_path):
        author = make_student(db)
        teacher = uid(db, "teacher02")
        poster_id = submit_material(
            db, author, "成品海报", content="海报", filename="poster.jpg.png",
            file_bytes=PNG_BYTES, upload_dir=str(tmp_path), group_name="海报",
        )
        sticker_id = submit_material(
            db, author, "透明贴纸", content="贴纸", filename="sticker.png",
            file_bytes=PNG_BYTES, upload_dir=str(tmp_path), group_name="素材",
        )
        review_material(db, poster_id, teacher, "teacher", "approve")
        review_material(db, sticker_id, teacher, "teacher", "approve")
        assert [i["title"] for i in list_materials(db, "approved", group_name="海报")] == ["成品海报"]
        assert [i["title"] for i in list_materials(db, "approved", group_name="素材")] == ["透明贴纸"]
        payload, count = build_material_pack(db, str(tmp_path), group_name="素材")
        assert count == 1
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            manifest = archive.read("manifest.md").decode("utf-8")
            assert "透明贴纸" in manifest and "成品海报" not in manifest

    def test_gallery_group_filter_and_badges(self, client, db, login):
        author = make_student(db)
        teacher = uid(db, "teacher02")
        for title, group in (("招新海报", "海报"), ("盾牌贴纸", "素材")):
            material_id = submit_material(db, author, title, content="反诈", filename=f"{group}.png", file_bytes=PNG_BYTES, upload_dir=client.application.config["UPLOAD_FOLDER"], group_name=group)
            review_material(db, material_id, teacher, "teacher", "approve")
        login("student01", "Student@123")
        html = client.get("/materials?group=素材").get_data(as_text=True)
        assert "盾牌贴纸" in html and "招新海报" not in html
        assert "进入创作工坊" in html
        full = client.get("/materials").get_data(as_text=True)
        assert "招新海报" in full and "盾牌贴纸" in full

    def test_studio_page_requires_login_and_contains_assets(self, client, db, login):
        assert client.get("/materials/studio").status_code == 302
        login("2024102099", "Student@123")
        page = client.get("/materials/studio")
        html = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "素材创作工坊" in html
        assert "material_studio.js" in html
        assert 'id="studioData"' in html
        assert "下载 PNG" in html
        assert "保存到素材库" in html

    def test_studio_save_creates_pending_poster(self, client, db, login):
        login("2024102099", "Student@123")
        data_url = "data:image/png;base64," + base64.b64encode(PNG_BYTES).decode("ascii")
        response = client.post(
            "/materials/studio/save",
            json={"title": "我的第一张反诈海报", "data_url": data_url},
        )
        body = response.get_json()
        assert response.status_code == 200
        assert body["ok"] is True
        row = db.execute("SELECT * FROM materials WHERE id = ?", (body["id"],)).fetchone()
        assert row["title"] == "我的第一张反诈海报"
        assert row["status"] == "pending"
        assert row["group_name"] == "海报"
        assert row["filename"].endswith(".png")
        assert os.path.exists(os.path.join(client.application.config["UPLOAD_FOLDER"], row["filename"]))

        bad = client.post("/materials/studio/save", json={"title": "坏数据", "data_url": "data:image/jpeg;base64,abc"})
        assert bad.status_code == 400
        assert "导出图片格式" in bad.get_json()["error"]
