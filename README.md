# Monitor de Requisições HTTP/HTTPS (Playwright & Rich)

Uma ferramenta profissional de linha de comando desenvolvida em Python para interceptar, visualizar e exportar o tráfego de rede (HTTP/HTTPS) de aplicações web em tempo real. Ideal para Engenharia Reversa de APIs, Auditoria de Segurança (DevSecOps), testes de QA e automação.

## 🚀 Funcionalidades

- **Captura Total:** Intercepta 100% do tráfego de rede, incluindo requisições XHR, Fetch, Scripts, CSS e Imagens.
- **Painel em Tempo Real:** Renderiza os dados no terminal utilizando a biblioteca `Rich`, apresentando status codes coloridos e tabelas dinâmicas.
- **Exportação de Dados:**
  - `JSON`: Salva logs detalhados (incluindo headers, payloads de requisição e corpo de resposta).
  - `HAR` (HTTP Archive): Salva o arquivo de sessão completo, perfeito para importação no Postman, Insomnia ou Chrome DevTools.
- **Filtros Avançados:** Permite filtrar tráfego por XHR/Fetch, tipo específico de recurso, ou substrings na URL.
- **Modo Headless:** Pode rodar o navegador em background sem poluir o ambiente gráfico.
- **Seguro contra Crashes:** Processamento seguro de respostas para evitar travamentos ao interceptar conteúdos binários (como vídeos e imagens).

## 🛠️ Tecnologias Utilizadas

- **[Python 3](https://www.python.org/)**
- **[Playwright](https://playwright.dev/python/)**: Para automação do navegador e interceptação nativa de requisições.
- **[Rich](https://rich.readthedocs.io/)**: Para formatação e renderização do terminal em tempo real.
- **JSON & HAR**: Formatos de serialização de saída.


<img width="1333" height="786" alt="image" src="https://github.com/user-attachments/assets/acd3b70d-5e04-4f0b-a63b-2f43cea488fe" />


## 📦 Instalação

1. Clone o repositório:
```bash
git clone https://github.com/pedrohublab/Monitor-de-requisicioes.git
cd Monitor-de-requisicioes
```

2. Instale as dependências Python:
```bash
pip install -r requirements.txt
```

3. Instale os navegadores do Playwright:
```bash
playwright install chromium
```

## 💻 Como Usar

O monitor possui uma interface de linha de comando flexível. Você pode rodar com os valores padrão ou usar parâmetros customizados.

### Uso Básico (Monitorar até apertar Ctrl+C)
```bash
python monitor_requisicoes.py --url https://example.com
```

### Filtrar Apenas Chamadas de API (XHR/Fetch)
Ideal para engenharia reversa de APIs escondidas no frontend.
```bash
python monitor_requisicoes.py --url https://example.com --filter-xhr
```

### Modo Headless com Timeout de 60 Segundos
Rodando silenciosamente em background.
```bash
python monitor_requisicoes.py --url https://example.com --timeout 60 --headless
```

### Filtrar por Substring Específica na URL
```bash
python monitor_requisicoes.py --url https://example.com --filter-url /api/v1/ --output-json dados_da_api.json
```

## 📖 Argumentos Disponíveis

| Parâmetro | Tipo | Padrão | Descrição |
| :--- | :--- | :--- | :--- |
| `--url` | String | `https://example.com` | URL do site alvo para monitorar. |
| `--timeout` | Int | `None` (Infinito) | Tempo limite em segundos antes de encerrar o monitor. |
| `--headless` | Flag | `False` | Oculta a interface do navegador. |
| `--filter-xhr` | Flag | `False` | Captura apenas as requisições XHR e Fetch. |
| `--filter-type` | String | `None` | Filtra por um tipo de recurso (ex: image, script, stylesheet). |
| `--filter-url` | String | `None` | Filtra urls que contenham a substring (ex: `/auth/`). |
| `--output-json` | String | `requisicoes.json` | Nome e caminho do arquivo JSON de exportação. |
| `--output-har` | String | `requisicoes.har` | Nome e caminho do arquivo HAR de exportação. |
| `--no-json` | Flag | `False` | Desabilita completamente a gravação de arquivos JSON. |
| `--no-har` | Flag | `False` | Desabilita completamente a gravação de arquivos HAR. |

## 🛡️ Aviso Legal
Este script é uma ferramenta para fins educacionais, testes de QA e auditorias autorizadas (DevSecOps). Sempre garanta que você possui autorização antes de interceptar e armazenar dados e sessões em ambientes de produção.
