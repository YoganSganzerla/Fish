"""Replotagem da simulação nominal de oxigênio dissolvido, sem alterar o modelo."""
from pathlib import Path
import argparse, csv, datetime as dt, json, math, hashlib, re

HERE = Path(__file__).resolve().parent
VERSION = "2.30.0"
ROOT = HERE.parent
REFERENCE = ROOT / "outputs/oxigenio/referencia"

def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f, delimiter=";")

def number(value):
    ret = float(value.replace(",", "."))
    if not math.isfinite(ret):
        raise ValueError("Valor não finito no CSV de OD")
    return ret

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def validate(series, reference):
    cfg = json.loads((reference / "config_executada.json").read_text())
    if (cfg["step_minutes"], cfg["warning_do_mg_L"], cfg["critical_do_mg_L"]) != (15, 5., 3.):
        raise ValueError("Esta visualização espera os limites 5/3 mg/L e passos de 15 min da referência.")
    data = {"od": [], "aer": [], "light": [], "warning": [], "critical": []}
    index = 0
    source_rows = list(rows(series))
    first = dt.datetime.fromisoformat(source_rows[0]["data_inicio"])
    data["start"] = first.date().isoformat()
    data["initial"] = number(source_rows[0]["od_inicio_mg_L"])
    data["available"] = cfg["aerators"]
    data["warning_limit"] = cfg["warning_do_mg_L"]
    data["critical_limit"] = cfg["critical_do_mg_L"]
    if first.time() != dt.time(0):
        raise ValueError("Esperado ciclo começando à meia-noite sintética.")
    if len(source_rows) % 96:
        raise ValueError("Esperados dias completos de 96 passos.")
    for i, row in enumerate(source_rows):
        start = dt.datetime.fromisoformat(row["data_inicio"])
        end = dt.datetime.fromisoformat(row["data_fim"])
        if start != first + dt.timedelta(minutes=15*i) or end != start + dt.timedelta(minutes=15) or int(row["dia_cultivo"]) != i//96+1:
            raise ValueError(f"Cronologia inválida no passo {i}")
        a, b = number(row["od_inicio_mg_L"]), number(row["od_mg_L"])
        if a != (data["od"][-1] if i else data["initial"]):
            raise ValueError("Descontinuidade na série OD.")
        if min(a,b) != number(row["od_min_intervalo_mg_L"]) or max(a,b) != number(row["od_max_intervalo_mg_L"]):
            raise ValueError("Extremos do intervalo não correspondem aos valores de início e fim.")
        n = int(row["aeradores_ligados"])
        if not 0 <= n <= int(row["aeradores_disponiveis"]) == cfg["aerators"]:
            raise ValueError("Quantidade de aeradores fora da referência nominal.")
        if row["periodo"] not in ("luz","sem_luz") or (row["periodo"] == "luz") != (number(row["radiacao_W_m2"]) > 0):
            raise ValueError("Período solar inconsistente.")
        if row["alerta_od"] not in ("True","False") or row["critico_od"] not in ("True","False"):
            raise ValueError("Flag inválida.")
        data["od"].append(b)
        data["aer"].append(n)
        data["light"].append("1" if row["periodo"] == "luz" else "0")
        data["warning"].append("1" if row["alerta_od"] == "True" else "0")
        data["critical"].append("1" if row["critico_od"] == "True" else "0")

    # Validação contra os arquivos publicados (arredondamento original a 8 algarismos).
    daily = list(rows(reference / "resumo_diario.csv"))
    if len(daily)*96 != len(source_rows):
        raise ValueError("Duração da série de 15 min não coincide com a referência.")
    for i, r in enumerate(daily):
        lo, hi = i*96, (i+1)*96
        begin = data["initial"] if lo == 0 else data["od"][lo-1]
        od = data["od"][lo:hi]
        if (int(r["dia_cultivo"]) != i+1 or r["data"] != (first+dt.timedelta(days=i)).date().isoformat()
            or abs(min(begin,*od)-number(r["od_min_mg_L"])) > 1e-6
            or abs(max(begin,*od)-number(r["od_max_mg_L"])) > 1e-6
            or abs(math.fsum(od)/96-number(r["od_media_mg_L"])) > 1e-6
            or max(data["aer"][lo:hi]) != int(r["aeradores_max"])
            or sum(data["aer"][lo:hi])/4 != number(r["aerador_horas"])
            or data["warning"][lo:hi].count("1")/4 != number(r["horas_alerta"])
            or data["critical"][lo:hi].count("1")/4 != number(r["horas_criticas"])):
            raise ValueError(f"Resumo diário divergente no dia {i+1}.")
    runs = list(rows(reference/"operacao_aeradores.csv"))
    i = 0
    for run in runs:
        n = int(run["aeradores_ligados"])
        j = i
        while j<len(data["aer"]) and data["aer"][j] == n:
            j += 1
        if j==i or dt.datetime.fromisoformat(run["inicio"]) != first+dt.timedelta(minutes=15*i) or dt.datetime.fromisoformat(run["fim"]) != first+dt.timedelta(minutes=15*j):
            raise ValueError("Agenda dos aeradores divergente.")
        i=j
    if i != len(source_rows):
        raise ValueError("Agenda incompleta.")
    data["source_sha256"] = sha(series)
    data["reference_daily_sha256"] = sha(reference/"resumo_diario.csv")
    data["reference_schedule_sha256"] = sha(reference/"operacao_aeradores.csv")
    for k in ("light","warning","critical"):
        data[k] = "".join(data[k])
    return data

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--series", type=Path, default=ROOT/"outputs/oxigenio/execucao/serie_od_15min.csv")
    p.add_argument("--reference", type=Path, default=REFERENCE)
    p.add_argument("--output", type=Path, default=ROOT/"outputs/oxigenio/interativo/index.html")
    p.add_argument("--plotly-js",type=Path,help="Bundle Plotly.js 2.30.0 para HTML offline")
    p.add_argument("--license",type=Path,help="Avisos de licença do bundle")
    a=p.parse_args()
    data=validate(a.series,a.reference)
    template=(HERE/"od_template.html").read_text(encoding="utf-8")
    notices=""
    if a.plotly_js:
        if not a.license:
            raise ValueError("Informe avisos de licença via --license.")
        js=a.plotly_js.read_text(encoding="utf-8")
        if not re.search(r"plotly\.js v"+re.escape(VERSION),js[:1000],re.I):
            raise ValueError("Versão inesperada de Plotly.js.")
        js=re.sub(r"</script",r"<\\/script",js,flags=re.I)
        plotly="<script>"+js+"</script>"
        notices='<script type="text/plain" id="plotly-license-notices">'+re.sub(r"</script",r"<\\/script",a.license.read_text(encoding="utf-8"),flags=re.I)+"</script>"
    else:
        plotly='<script src="https://cdn.plot.ly/plotly-'+VERSION+'.min.js" charset="utf-8"></script>'
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("</","<\\/")
    html=template.replace("@@DATA@@",payload).replace("@@PLOTLY@@",plotly).replace("@@LICENSE@@",notices)
    a.output.parent.mkdir(exist_ok=True,parents=True)
    a.output.write_text(html,encoding="utf-8")
    print(f"{a.output}: {len(data['od'])} intervalos validados; SHA-256 série OD {data['source_sha256']}")

if __name__=="__main__":
    main()
