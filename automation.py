import time
from typing import List, Dict, Callable, Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from openpyxl import load_workbook


def read_excel(path: str) -> List[Dict]:
    """Lê uma planilha xlsx e retorna lista de dicionários com chaves: cliente, produto, quantidade, categoria.

    Espera que a primeira linha da planilha contenha cabeçalhos. Mapeia automaticamente colunas
    com nomes parecidos (case-insensitive) para os campos esperados.
    """
    wb = load_workbook(filename=path, data_only=True)
    ws = wb.active

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []

    headers = [str(h).strip().lower() if h is not None else "" for h in rows[0]]

    # Função auxiliar para procurar índice por possíveis nomes
    def find_index(possible_names):
        for name in possible_names:
            if name in headers:
                return headers.index(name)
        return None

    idx_cliente = find_index(["cliente", "client", "cliente_nome", "nome"])
    idx_produto = find_index(["produto", "product", "produto_nome", "produto nome", "nome_produto"])
    idx_quantidade = find_index(["quantidade", "quantidade_produto", "qtd", "qty", "quantity"])
    idx_categoria = find_index(["categoria", "category", "categoria_produto", "categoria do produto"])

    mapped = []
    for row in rows[1:]:
        # pular linhas vazias
        if all(cell is None for cell in row):
            continue

        cliente = row[idx_cliente] if idx_cliente is not None and idx_cliente < len(row) else None
        produto = row[idx_produto] if idx_produto is not None and idx_produto < len(row) else None
        quantidade = row[idx_quantidade] if idx_quantidade is not None and idx_quantidade < len(row) else None
        categoria = row[idx_categoria] if idx_categoria is not None and idx_categoria < len(row) else None

        # normalizar
        cliente = str(cliente).strip() if cliente is not None else ""
        produto = str(produto).strip() if produto is not None else ""
        categoria = str(categoria).strip() if categoria is not None else ""
        try:
            quantidade = int(quantidade)
        except Exception:
            # tentar converter floats ou strings vazias
            try:
                quantidade = int(float(quantidade))
            except Exception:
                quantidade = 0

        mapped.append({
            "cliente": cliente,
            "produto": produto,
            "quantidade": quantidade,
            "categoria": categoria,
        })

    return mapped


def start_driver(headless: bool = False, implicit_wait: int = 5):
    """Inicializa o Chrome WebDriver usando webdriver-manager."""
    options = webdriver.ChromeOptions()
    if headless:
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    driver.implicitly_wait(implicit_wait)
    return driver


def submit_product(driver, base_url: str, product: Dict, wait_timeout: int = 10) -> None:
    """Preenche o formulário no site (baseado no `home.html`) e envia o registro.

    Usa IDs: cliente, produto, quantidade, categoria e o formulário com submit.
    """
    driver.get(base_url)

    wait = WebDriverWait(driver, wait_timeout)

    # esperar elementos
    cliente_el = wait.until(EC.presence_of_element_located((By.ID, "cliente")))
    produto_el = driver.find_element(By.ID, "produto")
    quantidade_el = driver.find_element(By.ID, "quantidade")
    categoria_el = driver.find_element(By.ID, "categoria")

    # limpar e preencher
    cliente_el.clear()
    cliente_el.send_keys(product.get("cliente", ""))

    produto_el.clear()
    produto_el.send_keys(product.get("produto", ""))

    quantidade_el.clear()
    quantidade_el.send_keys(str(product.get("quantidade", "")))

    # selecionar categoria via Select
    try:
        select = Select(categoria_el)
        value = product.get("categoria", "")
        # tentar selecionar pelo texto visível (mais comum)
        found = False
        if value:
            for opt in select.options:
                if opt.text.strip().lower() == value.strip().lower():
                    select.select_by_visible_text(opt.text)
                    found = True
                    break
        if not found:
            # se não achar, selecionar pela primeira opção diferente de vazia
            for opt in select.options:
                if opt.get_attribute('value') and opt.get_attribute('value').strip():
                    select.select_by_value(opt.get_attribute('value'))
                    break
    except Exception:
        # fallback: set via JS
        driver.execute_script("arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('change'))", categoria_el, product.get("categoria", ""))

    # submeter formulário
    # localizar botão salvar por classe .btn-save ou tipo submit
    try:
        save_btn = driver.find_element(By.CSS_SELECTOR, ".btn-save")
        save_btn.click()
    except Exception:
        # alternativa: submeter via JS no form
        driver.execute_script("document.getElementById('productForm').dispatchEvent(new Event('submit'))")

    # esperar mensagem de sucesso (se existir)
    try:
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".success-message.show")))
    except Exception:
        # pode ser que o site não mostre a classe imediatamente; só aguardar um breve tempo
        time.sleep(0.5)


def run_automation(excel_path: str, base_url: str, log_callback: Optional[Callable[[str], None]] = None, headless: bool = False):
    """Fluxo principal: lê a planilha e submete cada linha no site.

    log_callback: função opcional que recebe strings de log (p.ex. para a GUI).
    """
    def log(msg):
        print(msg)
        if log_callback:
            log_callback(msg)

    log(f"Lendo planilha: {excel_path}")
    records = read_excel(excel_path)
    total = len(records)
    log(f"{total} registro(s) lido(s)")

    if total == 0:
        log("Nenhum registro para processar")
        return

    driver = None
    try:
        log("Iniciando navegador...")
        driver = start_driver(headless=headless)
        for idx, rec in enumerate(records, start=1):
            log(f"[{idx}/{total}] Processando: {rec.get('cliente')} / {rec.get('produto')} / {rec.get('quantidade')} / {rec.get('categoria')}")
            try:
                submit_product(driver, base_url, rec)
                log(f"[{idx}/{total}] Sucesso")
            except Exception as e:
                log(f"[{idx}/{total}] Erro ao submeter: {e}")
            # pequeno delay para simular comportamento humano e evitar problemas
            time.sleep(0.5)
    finally:
        if driver:
            log("Encerrando navegador")
            try:
                driver.quit()
            except Exception:
                pass

    log("Automação finalizada")
