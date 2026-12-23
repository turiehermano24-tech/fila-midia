"""Fila de processamento de midia com transcodificacao.

Worker em Python: recebe arquivos de video, sonda o codec com ffprobe,
transcodifica o que nao e compativel (ex.: HEVC -> H.264/AAC) com
FFmpeg e registra cada etapa em SQLite, retomando sem duplicar.
Arquivos compactados sao abertos com protecao contra path traversal.
"""
import json, sqlite3, subprocess, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DB = "fila.db"

def db():
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS trabalhos(
        id INTEGER PRIMARY KEY, caminho TEXT UNIQUE, status TEXT,
        detalhe TEXT)""")
    return con

def codec_de(video: Path):
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_streams", str(video)],
        capture_output=True, text=True, check=True)
    for s in json.loads(out.stdout).get("streams", []):
        if s.get("codec_type") == "video":
            return s.get("codec_name")
    return None

def transcodificar(video: Path, destino: Path):
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(video),
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
         "-c:a", "aac", "-movflags", "+faststart", str(destino)],
        check=True, capture_output=True)

def extrair_seguro(compactado: Path, destino: Path):
    """Extrai zip recusando caminhos que escapam da pasta destino."""
    destino.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(compactado) as z:
        for nome in z.namelist():
            alvo = (destino / nome).resolve()
            if not str(alvo).startswith(str(destino.resolve())):
                continue  # path traversal: ignora
            if not nome.endswith("/"):
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_bytes(z.read(nome))

def processar(caminho: str):
    video = Path(caminho)
    con = db()
    linha = con.execute("SELECT status FROM trabalhos WHERE caminho=?",
                        (caminho,)).fetchone()
    if linha and linha[0] == "ok":
        return "ja feito"
    try:
        if codec_de(video) == "h264":
            detalhe = "compativel, sem transcodificar"
        else:
            transcodificar(video, video.with_suffix(".h264.mp4"))
            detalhe = "transcodificado para H.264/AAC"
        status = "ok"
    except Exception as e:  # registra e segue a fila
        status, detalhe = "erro", str(e)[:200]
    con.execute("INSERT OR REPLACE INTO trabalhos(caminho,status,detalhe)"
                " VALUES (?,?,?)", (caminho, status, detalhe))
    con.commit(); con.close()
    return status

def main(arquivos, vagas=3):
    with ThreadPoolExecutor(max_workers=vagas) as ex:
        print(list(ex.map(processar, arquivos)))

if __name__ == "__main__":
    import sys
    main(sys.argv[1:])
