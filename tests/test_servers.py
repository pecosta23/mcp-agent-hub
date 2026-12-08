from servers.cnpj import is_valid_cnpj, summarize
from servers.finance_br import accumulate_monthly, parse_sgs
from servers.notes import NoteStore


def test_parse_sgs_converts_brazilian_format():
    rows = [{"data": "01/11/2026", "valor": "0,39"}, {"data": "01/12/2026", "valor": "10.5"}]
    assert parse_sgs(rows) == [
        {"date": "2026-11-01", "value": 0.39},
        {"date": "2026-12-01", "value": 10.5},
    ]


def test_accumulate_monthly_compounds():
    assert accumulate_monthly([1.0, 1.0]) == 2.01
    assert accumulate_monthly([]) == 0.0


def test_cnpj_check_digits():
    assert is_valid_cnpj("11.222.333/0001-81")
    assert not is_valid_cnpj("11.222.333/0001-82")
    assert not is_valid_cnpj("11111111111111")
    assert not is_valid_cnpj("123")


def test_summarize_keeps_analyst_fields():
    out = summarize({"cnpj": "1", "razao_social": "ACME", "nome_fantasia": "", "qsa": [{"nome_socio": "A"}]})
    assert out["name"] == "ACME" and out["trade_name"] is None and out["partners"] == ["A"]


def test_note_store_search():
    s = NoteStore()
    s.add("Política de crédito", "limite máximo para PJ com menos de 2 anos", ["credito"])
    s.add("Churrasco", "sexta às 18h", [])
    hits = s.search("crédito OR limite")
    assert [h["title"] for h in hits] == ["Política de crédito"]
    assert s.recent(1)[0]["title"] == "Churrasco"
