# -*- coding: utf-8 -*-
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "evidence" / "m3"

EXPECTED_SHA256 = {
    "动火作业安全管理_更新版_20261114-2138.docx": (
        "07f640f6d70ef9ea28c642b5974e38e4cb69387a97441161bef8e7c7633d968d"
    ),
    "动火作业安全管理_更新版_提取.txt": (
        "9cd5a954513790e86647f5b60eb8d0fdd6ab3dd8f6065fe66c837853d636fd4c"
    ),
    "img1.jpeg": "ff4b5fbb021dcbd38bcb60986574db3348052d1ce069ddc3e5c82860f3fe3775",
    "img2.jpeg": "897fc2b13ea93a707c30e2b5a2c114ace5df5744644fe557b58bc530e54513ce",
    "img3.jpeg": "65bc51c05cae952c3e13aa8cb06b2b561bad58feec08154fbb32cce94e2fcbe9",
    "img4.jpeg": "3ed47fdf3cb806ec30ae215b4c9c77d6755d277eaa307ce623cab68349ebc061",
    "img5.jpeg": "690664734eda336eea87514755d543f68728fdae4e4508ccbd8032ff6b26c004",
    "img6.jpeg": "457fc79e551d5a0404bc584b875912dffd83e172c4de2cadab8b00894d30079c",
    "img7.jpeg": "0b3dbe95b7944807b12b2f5f1e66650b1d1e4602233a27a39d391df43db88de7",
}

AGENTARTS_SHA256 = {
    "agentarts-r1.png": (
        "3a7b3109ba87c4fb8c97f16f6c1253a1fae0b9694c43c0167b4aa91a8d52932e"
    ),
    "agentarts-r2r4.png": (
        "7f364bb4488d2f92e80dc1401dddf62da6a6b7ca8b85ccbff1aca36e3d6435e3"
    ),
}


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_evidence_pack_contains_all_files_with_expected_hashes():
    for name, digest in EXPECTED_SHA256.items():
        path = EVIDENCE / name
        assert path.exists(), name
        assert _sha256(path) == digest, name


def test_evidence_readme_lists_hashes_and_mapping():
    readme = (EVIDENCE / "README.md").read_text(encoding="utf-8")
    for digest in EXPECTED_SHA256.values():
        assert digest in readme
    for keyword in ("img1", "img7", "B 级", "m3-data-review-20261116.md"):
        assert keyword in readme
    for name, digest in AGENTARTS_SHA256.items():
        path = EVIDENCE / name
        assert path.exists(), name
        assert _sha256(path) == digest, name
        assert digest in readme


# 2026-11-16 图号修正：早期版本按工具返回顺序错标，以下为 OCR 实测的
# 文件 → 实际内容映射（每张图的哈希表行必须与内容关键词同行）。
EXPECTED_IMAGE_CONTENT = {
    "img1.jpeg": "SY 6303-2016 第 5 章",
    "img2.jpeg": "SY/T 6444-2018 5.6.1",
    "img3.jpeg": "SY/T 6444-2018 5.6.6",
    "img4.jpeg": "GB 30871-2022 5.1.1",
    "img5.jpeg": "GB 30871-2022 5.2.1",
    "img6.jpeg": "GB 30871-2022 5.3.1",
    "img7.jpeg": "GB 30871-2022 5.2.11",
}


def test_evidence_readme_image_rows_match_actual_content():
    readme = (EVIDENCE / "README.md").read_text(encoding="utf-8")
    for name, keyword in EXPECTED_IMAGE_CONTENT.items():
        rows = [line for line in readme.splitlines() if name in line]
        assert rows, f"README 未列出 {name}"
        assert any(keyword in row for row in rows), (name, keyword)
