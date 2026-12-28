"""Traz a narracao do ElevenLabs para o repositorio.

narracao/pedido.json:
  {"acao": "buscar", "inicio": "comeco do texto", "saida": "ep07", "max": 2}
      baixa do historico o audio ja gerado (nao gasta creditos)
  {"acao": "gerar", "texto": "...", "voice_id": "...", "saida": "ep08"}
      gera um audio novo (gasta creditos)
Os registros do GitHub sao publicos: nunca imprimir a chave nem o historico.
"""
import json, os, re, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

API = os.environ.get("ELEVEN_API", "https://api.elevenlabs.io")
MODELO = "eleven_v4"
LIMITE = 1500  # caracteres por pedido, para nao gastar creditos por engano


def chamar(caminho, corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(API + caminho, data=dados, headers={
        "xi-api-key": os.environ["ELEVENLABS_API_KEY"].strip(),
        "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(e.read()).get("detail", {})
            motivo = d.get("status") or d.get("code") if isinstance(d, dict) else ""
        except Exception:
            motivo = ""
        sys.exit(f"ElevenLabs recusou: erro {e.code} {motivo}")


def texto_de(item):
    if item.get("text"):
        return item["text"]
    return " ".join(p.get("text", "") for p in item.get("dialogue") or [])


def limpar(t):
    return re.sub(r"\s+", " ", t).strip().lower()


def main():
    if not os.environ.get("ELEVENLABS_API_KEY", "").strip():
        sys.exit("Falta o segredo ELEVENLABS_API_KEY neste repositorio.")
    p = json.loads(Path("narracao/pedido.json").read_text(encoding="utf-8"))
    saida = p["saida"]
    if not re.fullmatch(r"[a-z0-9_-]{1,40}", saida):
        sys.exit("Nome de saida invalido.")
    pasta = Path("narracao") / saida
    pasta.mkdir(parents=True, exist_ok=True)

    if p["acao"] == "buscar":
        inicio = limpar(p["inicio"])
        if len(inicio) < 15:
            sys.exit("O inicio do texto e curto demais.")
        achados, cursor = [], None
        for _ in range(3):
            q = {"page_size": 100}
            if cursor:
                q["start_after_history_item_id"] = cursor
            h = json.loads(chamar("/v1/history?" + urllib.parse.urlencode(q)))
            achados += [i for i in h["history"] if limpar(texto_de(i)).startswith(inicio)]
            cursor = h.get("last_history_item_id")
            if achados or not h.get("has_more"):
                break
        if not achados:
            sys.exit("Nao achei essa narracao no historico.")
        for n, i in enumerate(achados[: int(p.get("max", 2))], 1):
            ident = urllib.parse.quote(i["history_item_id"], safe="")
            (pasta / f"voz_{n}.mp3").write_bytes(chamar(f"/v1/history/{ident}/audio"))
            (pasta / f"voz_{n}.json").write_text(json.dumps(
                {k: i.get(k) for k in ("voice_id", "voice_name", "model_id", "settings")},
                ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"voz_{n}.mp3 salvo")
    elif p["acao"] == "gerar":
        texto = p["texto"]
        if len(texto) > LIMITE:
            sys.exit(f"Texto com {len(texto)} caracteres; o limite e {LIMITE}.")
        if (pasta / "voz_1.mp3").exists():
            sys.exit("Ja existe voz nessa pasta. Use outro nome de saida.")
        voz = urllib.parse.quote(p["voice_id"], safe="")
        audio = chamar(f"/v1/text-to-speech/{voz}?output_format=mp3_44100_128",
                       {"text": texto, "model_id": MODELO})
        (pasta / "voz_1.mp3").write_bytes(audio)
        print("voz_1.mp3 salvo")
    else:
        sys.exit("Acao desconhecida.")


if __name__ == "__main__":
    main()
