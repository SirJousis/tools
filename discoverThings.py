import requests
import argparse
import json
from bs4 import BeautifulSoup

# ── URLs ──────────────────────────────────────────────────────────────────────
HACKERTARGET_URL = "https://api.hackertarget.com/hostsearch/?q={}"
CERTSPOTTER_URL  = "https://api.certspotter.com/v1/issuances?domain={}&include_subdomains=true&expand=dns_names"
DNSDUMPSTER_URL  = "https://dnsdumpster.com"

TIMEOUT = 15

# ── Fuentes ───────────────────────────────────────────────────────────────────
def desde_hackertarget(dominio: str) -> set[str]:
    subdominios = set()
    try:
        r = requests.get(HACKERTARGET_URL.format(dominio), timeout=TIMEOUT)
        r.raise_for_status()

        if "API count exceeded" in r.text:
            print("[!] HackerTarget: límite de requests alcanzado")
            return subdominios

        for linea in r.text.splitlines():
            if "," in linea:
                sub = linea.split(",")[0].strip()
                if sub:
                    subdominios.add(sub)

    except requests.exceptions.Timeout:
        print("[-] HackerTarget: timeout")
    except requests.exceptions.RequestException as e:
        print(f"[-] HackerTarget: error de red → {e}")

    return subdominios


def desde_certspotter(dominio: str) -> set[str]:
    subdominios = set()
    try:
        r = requests.get(CERTSPOTTER_URL.format(dominio), timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()

        for entry in data:
            for nombre in entry.get("dns_names", []):
                nombre = nombre.strip().lstrip("*.")
                if nombre:
                    subdominios.add(nombre)

    except requests.exceptions.Timeout:
        print("[-] CertSpotter: timeout")
    except requests.exceptions.RequestException as e:
        print(f"[-] CertSpotter: error de red → {e}")
    except json.JSONDecodeError:
        print("[-] CertSpotter: respuesta no es JSON válido")

    return subdominios


RAPIDDNS_URL = "https://rapiddns.io/subdomain/{}?full=1"

def desde_rapiddns(dominio: str) -> set[str]:
    """RapidDNS — scraping simple de tabla HTML, sin auth ni CSRF."""
    subdominios = set()
    try:
        r = requests.get(
            RAPIDDNS_URL.format(dominio),
            timeout=TIMEOUT,
            headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/120.0"}
        )
        r.raise_for_status()

        soup = BeautifulSoup(r.text, "html.parser")
        tabla = soup.find("table", {"id": "table"})

        if not tabla:
            print("[!] RapidDNS: tabla no encontrada en respuesta")
            return subdominios

        for fila in tabla.find_all("tr")[1:]:  # saltar header
            celdas = fila.find_all("td")
            if celdas:
                sub = celdas[0].get_text(strip=True).lower()
                if sub.endswith(f".{dominio}") or sub == dominio:
                    subdominios.add(sub)

    except requests.exceptions.Timeout:
        print("[-] RapidDNS: timeout")
    except requests.exceptions.RequestException as e:
        print(f"[-] RapidDNS: error de red → {e}")

    return subdominios

# ── Core ──────────────────────────────────────────────────────────────────────
def enumerar_subdominios(dominio: str) -> list[str]:
    resultados = {}

    fuentes = {
        "HackerTarget":  desde_hackertarget,
        "CertSpotter":   desde_certspotter,
        "RapidDNS":      desde_rapiddns,
    }

    total = set()
    for nombre, fn in fuentes.items():
        print(f"[*] Consultando {nombre}...")
        subs = fn(dominio)
        print(f"    → {len(subs)} subdominios encontrados")
        resultados[nombre] = subs
        total |= subs

    # ── Resumen por fuente ────────────────────────────────────────────────────
    print("\n[*] Resumen por fuente:")
    for nombre, subs in resultados.items():
        print(f"    {nombre:<15} {len(subs):>4} subdominios")

    return sorted(total)


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Enumeración de subdominios (HackerTarget + CertSpotter + DNSDumpster)"
    )
    parser.add_argument("dominio", help="Dominio objetivo (ej: example.com)")
    parser.add_argument("-o", "--output", help="Guardar resultados en archivo .txt", metavar="ARCHIVO")
    args = parser.parse_args()

    print(f"\n[*] Objetivo: {args.dominio}")
    print("=" * 45)

    subdominios = enumerar_subdominios(args.dominio)

    print(f"\n[+] Total único: {len(subdominios)} subdominios\n")
    for sub in subdominios:
        print(f"  {sub}")

    if args.output:
        with open(args.output, "w") as f:
            f.write("\n".join(subdominios))
        print(f"\n[✓] Guardado en: {args.output}")


if __name__ == "__main__":
    main()