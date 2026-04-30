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
