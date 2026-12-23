# Fila de midia com transcodificacao

Worker em Python que processa videos em fila: sonda o codec com
ffprobe, transcodifica o incompativel (HEVC e afins) para H.264/AAC
com FFmpeg, abre arquivos compactados com protecao contra path
traversal e registra cada etapa em SQLite para retomar sem duplicar.

## Tecnologias
Python, FFmpeg/ffprobe, SQLite, concorrencia com limite de vagas,
extracao segura de compactados.

## Como rodar
```bash
python fila.py video1.mp4 video2.mkv
```
