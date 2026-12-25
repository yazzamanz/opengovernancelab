"""scripts/test_packs.sh: the tests' pinned law packs come from the cache, the release or Lovdata, and only the pinned edition is taken."""

import hashlib
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "test_packs.sh"
LAWS, RULES = b"the pinned laws", b"the pinned regulations"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(tmp_path: Path):
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env |= {
        "NLOD_PACK": str(tmp_path / "in/gjeldende-lover.tar.bz2"),
        "NLOD_PACK_SHA256": sha(LAWS),
        "NLOD_FORSKRIFT_PACK": str(tmp_path / "in/gjeldende-sentrale-forskrifter.tar.bz2"),
        "NLOD_FORSKRIFT_PACK_SHA256": sha(RULES),
        "OGL_TEST_PACKS_ADDRESS": (tmp_path / "release").as_uri(),
        "OGL_LOVDATA_ADDRESS": (tmp_path / "lovdata").as_uri(),
    }
    return subprocess.run(["bash", str(SCRIPT), "fetch"], env=env, capture_output=True, text=True)


def put(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def test_an_empty_cache_is_filled_from_the_release_when_lovdata_has_moved_on(tmp_path: Path):
    put(tmp_path / f"release/gjeldende-lover-{sha(LAWS)[:16]}.tar.bz2", LAWS)
    put(tmp_path / f"release/gjeldende-sentrale-forskrifter-{sha(RULES)[:16]}.tar.bz2", RULES)
    put(tmp_path / "lovdata/gjeldende-lover.tar.bz2", b"newer")
    done = run(tmp_path)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "in/gjeldende-lover.tar.bz2").read_bytes() == LAWS


def test_a_new_pin_comes_from_lovdata_and_a_stale_cached_pack_is_replaced(tmp_path: Path):
    put(tmp_path / "in/gjeldende-lover.tar.bz2", b"stale")
    put(tmp_path / "in/gjeldende-sentrale-forskrifter.tar.bz2", RULES)
    put(tmp_path / "lovdata/gjeldende-lover.tar.bz2", LAWS)
    done = run(tmp_path)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "in/gjeldende-lover.tar.bz2").read_bytes() == LAWS


def test_another_edition_stops_the_run_and_is_not_left_behind(tmp_path: Path):
    put(tmp_path / "lovdata/gjeldende-lover.tar.bz2", b"newer")
    put(tmp_path / "in/gjeldende-sentrale-forskrifter.tar.bz2", RULES)
    done = run(tmp_path)
    assert done.returncode == 1
    assert "update the checksum" in done.stdout
    assert not (tmp_path / "in/gjeldende-lover.tar.bz2").exists()
