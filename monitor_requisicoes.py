"""
monitor_requisicoes.py
======================
Monitor de requisições HTTP/HTTPS usando Playwright.
"""

import json
import sys
import time
import signal
import argparse
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional

from playwright.sync_api import sync_playwright, Page, Response, Request
from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich.panel import Panel
from rich.text import Text
from rich import box

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

CONSOLE = Console()
MAX_BODY_LENGTH = 512
MAX_CONSOLE_BODY_LENGTH = 128


class MonitorTimeout:
    def __init__(self, timeout_seconds: Optional[int] = None):
        self.timeout = timeout_seconds if timeout_seconds and timeout_seconds > 0 else None
        self.start_time = time.time()
        self.running = True

    def elapsed(self) -> float:
        return time.time() - self.start_time

    def check(self) -> bool:
        if self.timeout and self.elapsed() >= self.timeout:
            self.running = False
        return self.running

    def stop(self, signum=None, frame=None):
        self.running = False


def _truncar(texto: str, max_length: int = MAX_CONSOLE_BODY_LENGTH, suffix: str = "...") -> str:
    if not texto:
        return texto or ""
    texto_limpo = texto.replace("\n", " ").replace("\r", " ")
    if len(texto_limpo) <= max_length:
        return texto_limpo
    return texto_limpo[:max_length] + suffix


def _formatar_tempo(ms: float) -> str:
    if ms < 0:
        return "0 ms"
    if ms < 1000:
        return f"{ms:.1f} ms"
    return f"{ms / 1000:.2f} s"


def _formatar_bytes(n: int) -> str:
    n_float = float(n)
    for unit in ["B", "KB", "MB", "GB"]:
        if abs(n_float) < 1024:
            return f"{n_float:.1f} {unit}"
        n_float /= 1024
    return f"{n_float:.1f} GB"


def _inferir_tipo_recurso(request: Request, response: Optional[Response] = None) -> str:
    tipo = request.resource_type
    if tipo:
        return tipo

    if response:
        ct = response.headers.get("content-type", "").lower()
        if "json" in ct:
            return "xhr"
        if "javascript" in ct:
            return "script"
        if "css" in ct:
            return "stylesheet"
        if "image" in ct:
            return "image"
        if "html" in ct:
            return "document"
    return "other"


def _extrair_body(request: Request, response: Response) -> str:
    content_type = response.headers.get("content-type", "").lower()
    
    tipos_binarios = ["image/", "audio/", "video/", "font/", "application/pdf", "application/zip", "octet-stream"]
    if any(b in content_type for b in tipos_binarios):
        return f"[Conteúdo Binário: {content_type}]"

    try:
        if "application/json" in content_type or "json" in request.url.lower():
            try:
                json_data = response.json()
                return json.dumps(json_data, ensure_ascii=False, default=str)
            except Exception:
                pass
        return response.text() or ""
    except Exception:
        return "[Sem corpo / Não foi possível ler]"


def processar_requisicao(
    page: Page, request: Request, response: Response, filtros: dict = None
) -> Optional[dict]:
    filtros = filtros or {}
    tipo_recurso = _inferir_tipo_recurso(request, response)

    if filtros.get("apenas_xhr") and tipo_recurso not in ("xhr", "fetch"):
        return None

    if filtros.get("tipo") and tipo_recurso != filtros["tipo"]:
        return None

    if filtros.get("url_contem") and filtros["url_contem"] not in request.url:
        return None

    req_body = ""
    try:
        req_body = request.post_data or ""
    except Exception:
        pass

    resp_body = _extrair_body(request, response)

    if len(resp_body) > MAX_BODY_LENGTH:
        resp_body_truncado = _truncar(resp_body, MAX_BODY_LENGTH)
    else:
        resp_body_truncado = resp_body

    req_headers = dict(request.headers)
    resp_headers = dict(response.headers)

    try:
        timing = request.timing
        if timing and timing.get("responseEnd", -1) >= 0:
            duration_ms = timing.get("responseEnd", 0)
        else:
            duration_ms = 0.0
    except Exception:
        duration_ms = 0.0

    registro = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "url": request.url,
        "metodo": request.method,
        "status_code": response.status,
        "status_text": response.status_text,
        "tipo_recurso": tipo_recurso,
        "headers_requisicao": req_headers,
        "headers_resposta": resp_headers,
        "body_requisicao": req_body[:MAX_BODY_LENGTH] if req_body else "",
        "body_resposta": resp_body_truncado,
        "body_resposta_completo": resp_body,
        "duracao_ms": round(duration_ms, 2),
        "tamanho_resposta": len(resp_body.encode("utf-8", errors="ignore")),
        "redirect_url": response.headers.get("location", "")
        if response.status in (301, 302, 303, 304, 307, 308)
        else "",
    }
    return registro


class ConsoleMonitor:
    def __init__(self):
        self.requisicoes_para_exibir = []
        self.total_capturado = 0

    def adicionar(self, registro: dict):
        self.total_capturado += 1
        self.requisicoes_para_exibir.append(registro)
        if len(self.requisicoes_para_exibir) > 20:
            self.requisicoes_para_exibir.pop(0)

    def renderizar(self) -> Table:
        tabela = Table(
            title=f"🌐 Monitor de Requisições HTTP/HTTPS (Total Capturado: {self.total_capturado})",
            title_style="bold cyan",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold magenta",
            collapse_padding=True,
        )
        tabela.add_column("Método", style="bold green", width=7)
        tabela.add_column("Status", width=8)
        tabela.add_column("Tipo", style="cyan", width=10)
        tabela.add_column("Duração", style="white", width=10)
        tabela.add_column("URL", style="bold blue", width=45, overflow="ellipsis")
        tabela.add_column("Body (Resposta)", style="dim white", width=35, overflow="ellipsis")

        if not self.requisicoes_para_exibir:
            tabela.add_row("--", "--", "--", "--", "Aguardando requisições...", "--")
            return tabela

        for reg in reversed(self.requisicoes_para_exibir):
            status = reg["status_code"]
            if status < 300:
                status_style = f"[bold green]{status}[/bold green]"
            elif status < 400:
                status_style = f"[bold yellow]{status}[/bold yellow]"
            else:
                status_style = f"[bold red]{status}[/bold red]"

            url_exib = _truncar(reg["url"], 75)
            body_exib = _truncar(reg.get("body_resposta", ""), 50)

            tabela.add_row(
                reg["metodo"],
                status_style,
                reg["tipo_recurso"],
                _formatar_tempo(reg["duracao_ms"]),
                url_exib,
                body_exib,
            )
        return tabela


def monitorar_site(
    url: str = "https://example.com",
    timeout: Optional[int] = None,
    headless: bool = False,
    filtros: dict = None,
    exportar_json: bool = True,
    exportar_har: bool = True,
    json_path: str = "requisicoes.json",
    har_path: str = "requisicoes.har",
):
    filtros = filtros or {}
    timeout_ctrl = MonitorTimeout(timeout)

    original_handler = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, timeout_ctrl.stop)

    console_monitor = ConsoleMonitor()
    todas_requisicoes = []

    CONSOLE.print(
        Panel(
            f"[bold cyan]🌐 Monitor de Requisições HTTP/HTTPS[/bold cyan]\n"
            f"📍 Alvo: [link={url}]{url}[/link]\n"
            f"⏱️ Timeout: [bold]{'∞' if not timeout else f'{timeout}s'}[/bold]\n"
            f"👁️ Modo: [bold]{'Headless' if headless else 'Visível'}[/bold]\n"
            f"🔍 Filtros: [bold]{filtros if filtros else 'Todos'}[/bold]\n"
            f"💾 Exportação: [bold]JSON ({json_path}): {exportar_json} | HAR ({har_path}): {exportar_har}[/bold]\n"
            f"📝 Pressione [bold]Ctrl+C[/bold] para interromper.",
            title="Configuração Inicial",
            border_style="bold green",
            box=box.ROUNDED,
        )
    )

    try:
        with sync_playwright() as p:
            navegador = p.chromium.launch(
                headless=headless,
                args=[
                    "--disable-web-security",
                    "--disable-features=V8OptimizeFunction",
                    "--window-size=1280,900",
                ],
            )

            context_kwargs = {
                "viewport": {"width": 1280, "height": 900},
                "user_agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                ),
                "java_script_enabled": True,
                "has_touch": False,
            }

            if exportar_har:
                context_kwargs["record_har_path"] = har_path

            contexto = navegador.new_context(**context_kwargs)
            pagina = contexto.new_page()

            def on_response(response: Response):
                try:
                    request = response.request
                    registro = processar_requisicao(pagina, request, response, filtros)
                    if registro:
                        todas_requisicoes.append(registro)
                        console_monitor.adicionar(registro)
                except Exception:
                    pass

            pagina.on("response", on_response)

            CONSOLE.print(f"[bold yellow]Navegando para:[/bold yellow] {url}")
            try:
                pagina.goto(url, wait_until="domcontentloaded", timeout=45000)
            except Exception as e:
                CONSOLE.print(f"[bold red]Aviso/Erro na navegação inicial:[/bold red] {e}")

            with Live(console_monitor.renderizar(), console=CONSOLE, refresh_per_second=4) as live:
                while timeout_ctrl.check():
                    try:
                        pagina.wait_for_timeout(200)
                        live.update(console_monitor.renderizar())
                    except Exception:
                        break

            contexto.close()
            navegador.close()

    except KeyboardInterrupt:
        CONSOLE.print("\n[bold yellow]Monitoramento interrompido pelo usuário (Ctrl+C).[/bold yellow]")
    finally:
        signal.signal(signal.SIGINT, original_handler)

    CONSOLE.print(f"\n[bold green]Monitoramento concluído![/bold green] Total de requisições capturadas: [bold]{len(todas_requisicoes)}[/bold]")

    if exportar_json:
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(todas_requisicoes, f, ensure_ascii=False, indent=2)
            CONSOLE.print(f"✅ Requisições salvas em JSON: [bold cyan]{json_path}[/bold cyan]")
        except Exception as e:
            CONSOLE.print(f"❌ Erro ao salvar JSON: {e}")

    if exportar_har:
        if Path(har_path).exists():
            CONSOLE.print(f"✅ Arquivo HAR gerado: [bold cyan]{har_path}[/bold cyan]")
        else:
            CONSOLE.print(f"⚠️ Arquivo HAR não foi encontrado em: {har_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Monitor completo de requisições HTTP/HTTPS com Playwright."
    )
    parser.add_argument("--url", type=str, default="https://example.com", help="URL do site alvo.")
    parser.add_argument("--timeout", type=int, default=None, help="Tempo limite de monitoramento em segundos.")
    parser.add_argument("--headless", action="store_true", help="Executa o navegador em modo headless.")
    parser.add_argument("--filter-xhr", action="store_true", help="Filtra apenas requisições XHR e Fetch.")
    parser.add_argument("--filter-type", type=str, default=None, help="Filtra por tipo de recurso (ex: image, script, xhr).")
    parser.add_argument("--filter-url", type=str, default=None, help="Filtra por substring na URL.")
    parser.add_argument("--output-json", type=str, default="requisicoes.json", help="Caminho do arquivo de saída JSON.")
    parser.add_argument("--output-har", type=str, default="requisicoes.har", help="Caminho do arquivo de saída HAR.")
    parser.add_argument("--no-json", action="store_true", help="Desativa exportação JSON.")
    parser.add_argument("--no-har", action="store_true", help="Desativa exportação HAR.")

    args = parser.parse_args()

    filtros = {
        "apenas_xhr": args.filter_xhr,
        "tipo": args.filter_type,
        "url_contem": args.filter_url,
    }

    monitorar_site(
        url=args.url,
        timeout=args.timeout,
        headless=args.headless,
        filtros=filtros,
        exportar_json=not args.no_json,
        exportar_har=not args.no_har,
        json_path=args.output_json,
        har_path=args.output_har,
    )


if __name__ == "__main__":
    main()
