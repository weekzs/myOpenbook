from open_notebook.video_notes.downloader import BiliDownloader


def test_normalize_bilibili_url_removes_tracking_and_keeps_page():
    url = (
        "https://www.bilibili.com/video/BV1234567?spm_id_from=333.999"
        "&vd_source=abc&p=3&share_source=copy"
    )

    assert BiliDownloader.normalize_bilibili_url(url) == (
        "https://www.bilibili.com/video/BV1234567/?p=3"
    )


def test_playlist_items_from_indices():
    assert BiliDownloader.playlist_items_from_indices([3, 1, 3, 2]) == "1,2,3"
    assert BiliDownloader.playlist_items_from_indices([]) is None


def test_bilibili_downloader_bypasses_system_proxy_by_default(tmp_path, monkeypatch):
    monkeypatch.delenv("BILIBILI_PROXY", raising=False)
    monkeypatch.delenv("BILIBILI_USE_SYSTEM_PROXY", raising=False)
    downloader = BiliDownloader(tmp_path / "audio", tmp_path / "video")

    assert downloader._build_ydl_opts()["proxy"] == ""


def test_bilibili_downloader_accepts_cookie_configuration(tmp_path, monkeypatch):
    cookie_file = tmp_path / "cookies.txt"
    monkeypatch.setenv("BILIBILI_COOKIE_FILE", str(cookie_file))
    monkeypatch.setenv("BILIBILI_COOKIES_FROM_BROWSER", "edge")
    downloader = BiliDownloader(tmp_path / "audio", tmp_path / "video")

    opts = downloader._build_ydl_opts()

    assert opts["cookiefile"] == str(cookie_file)
    assert opts["cookiesfrombrowser"] == ("edge",)
