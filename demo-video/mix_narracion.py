"""Sincroniza clips de voz con las escenas reales del storyboard."""
import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ffmpeg", required=True)
    parser.add_argument("--ffprobe", required=True)
    args = parser.parse_args()
    storyboard = json.loads((ROOT / "storyboard.json").read_text(encoding="utf-8"))
    cmd = [args.ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(ROOT / "output/product-demo.mp4")]
    filters, labels = [], []
    cursor = 0.0
    for scene in storyboard["scenes"]:
        duration = (scene["duration"] if scene["kind"] == "still" else
                    scene["trim"]["end"] - scene["trim"]["start"])
        audio = ROOT / "diagnostics" / "voz" / (scene["id"] + ".mp3")
        if audio.exists():
            probe = subprocess.check_output([args.ffprobe, "-v", "error", "-show_entries", "format=duration",
                                             "-of", "default=noprint_wrappers=1:nokey=1", str(audio)], text=True)
            if float(probe) > duration:
                raise ValueError(f"La narración de {scene['id']} supera su escena ({probe.strip()} > {duration:.2f}s)")
            index = len(labels) + 1
            cmd.extend(["-i", str(audio)])
            filters.append(f"[{index}:a]adelay={round(cursor * 1000)}:all=1[a{index}]")
            labels.append(f"[a{index}]")
        cursor += duration
    if not labels:
        raise ValueError("No se encontraron clips de narración")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:duration=longest:normalize=0,apad[aout]")
    cmd.extend(["-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[aout]", "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k", "-t", f"{cursor:.3f}", "-movflags", "+faststart",
                str(ROOT / "output/silencio-cero-narrado.mp4")])
    subprocess.run(cmd, check=True)
    print("Narración sincronizada con las escenas.")


if __name__ == "__main__":
    main()
