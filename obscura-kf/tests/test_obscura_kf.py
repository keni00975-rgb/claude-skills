"""Offline tests: a fake network, no site is contacted. Run: python3 tests/test_obscura_kf.py"""
import http.server
import os
import re
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import obscura_kf as kf

REAL_LOOKUP = kf.socket.getaddrinfo


class Fake:
    def __init__(self, status=200, body=b"", kind="text/html", location=None):
        self.status_code, self.body = status, body
        self.headers = {"content-type": kind}
        if location:
            self.headers["location"] = location
        self.is_redirect = bool(location)


LAW = """<html><head><title>Lei 1</title></head><body><nav>menu menu</nav>
<p>Art. 1º Texto vigente da lei, com tamanho suficiente para leitura.</p>
<p><strike>Art. 2º Texto antigo.</strike></p>
<strike><p>Art. 3º Bloco antigo.</p></strike>
<p>Art. 4º Vale <span style="text-decoration: line-through">isto não</span> aquilo.
<a href="/lei2.htm">Lei 2</a> <a href="#x">âncora</a></p><footer>rodapé</footer></body></html>"""


def site(pages, robots=Fake(404)):
    asked = []

    def get(self, url):
        asked.append(url)
        r = robots if url.endswith("/robots.txt") else pages[url]
        return r, r.body
    return mock.patch.object(kf.Reader, "_get", get), asked


class Tests(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(kf.socket, "getaddrinfo", side_effect=OSError)
        p.start()
        self.addCleanup(p.stop)

    def read(self, pages, url="https://a.gov.br/x", **k):
        patch, self.asked = site(pages, **k)
        with patch:
            return kf.read(kf.Reader(delay=0), url)

    def stop(self, code, *a, **k):
        with self.assertRaises(kf.Stop) as e:
            self.read(*a, **k)
        self.assertEqual(e.exception.code, code)

    def test_law_text_struck_and_links(self):
        page = self.read({"https://a.gov.br/x": Fake(body=LAW.encode("cp1252"), kind="text/html; charset=windows-1252")})
        self.assertEqual(page["text"], [
            "Art. 1º Texto vigente da lei, com tamanho suficiente para leitura.",
            "[STRUCK OUT: Art. 2º Texto antigo.]",
            "[STRUCK OUT: Art. 3º Bloco antigo.]",
            "Art. 4º Vale [STRUCK OUT: isto não] aquilo. Lei 2 âncora"])
        self.assertEqual(page["links"], [{"text": "Lei 2", "url": "https://a.gov.br/lei2.htm"}])

    def test_article_is_preferred(self):
        body = f"<body><div>barra lateral</div><article><p>{'palavra ' * 80}</p></article></body>"
        page = self.read({"https://a.gov.br/x": Fake(body=body.encode())})
        self.assertNotIn("barra", " ".join(page["text"]))

    def test_date_from_structured_data(self):
        body = b'<head><script type="application/ld+json">{"datePublished": "2026-12-23"}</script></head>' + LAW.encode()
        self.assertEqual(self.read({"https://a.gov.br/x": Fake(body=body)})["published"], "2026-12-23")

    def test_refusals(self):
        for status in (401, 403, 429, 451):
            self.stop(3, {"https://a.gov.br/x": Fake(status)})
        self.stop(3, {"https://a.gov.br/x": Fake(503, b"<title>Just a moment...</title>")})
        self.stop(3, {"https://a.gov.br/x": Fake(200, b"<body>Ola<div class='g-recaptcha'></div></body>")})
        self.stop(1, {"https://a.gov.br/x": Fake(404)})
        self.stop(6, {"https://a.gov.br/x": Fake(200, b"<body><div id=root></div></body>")})

    def test_robots_blocks_before_page_is_requested(self):
        self.stop(3, {}, robots=Fake(body=b"User-agent: *\nDisallow: /x"))
        self.assertEqual(self.asked, ["https://a.gov.br/robots.txt"])
        self.stop(3, {}, robots=Fake(500))

    def test_robots_rules(self):
        rules, delay = kf.parse_robots(
            "User-agent: Other\nDisallow: /\n\nUser-agent: *\nCrawl-delay: 5\nDisallow: /a\nAllow: /a/b\nDisallow: /*.pdf$\n")
        self.assertEqual(delay, 5)
        for path, ok in (("/", 1), ("/a", 0), ("/a/b/c", 1), ("/z.pdf", 0), ("/z.pdf?x=1", 1)):
            self.assertEqual(kf.allowed(rules, path), bool(ok), path)
        self.assertFalse(kf.allowed(kf.parse_robots("User-agent: *\nAllow: /\nUser-agent: obscurakf\nDisallow: /")[0], "/q"))
        self.assertTrue(kf.allowed(kf.parse_robots("User-agent: *\nDisallow:")[0], "/q"))

    def test_scope_and_private_addresses(self):
        for url in ("https://www.tiktok.com/@a", "https://instagram.com/a", "http://localhost/", "http://127.0.0.1/",
                    "http://169.254.169.254/", "http://[::1]/", "http://10.0.0.1/", "http://intranet/"):
            self.stop(4, {}, url)
            self.assertEqual(self.asked, [])
        with mock.patch.object(kf.socket, "getaddrinfo", return_value=[(0, 0, 0, "", ("192.168.0.1", 0))]):
            self.stop(4, {})
        for url in ("file:///etc/passwd", "ftp://a.com/", "https://user:pw@a.com/"):
            self.stop(2, {}, url)

    def test_redirect_is_checked_again(self):
        self.stop(4, {"https://a.gov.br/x": Fake(302, location="http://169.254.169.254/latest")})
        self.stop(4, {"https://a.gov.br/x": Fake(302, location="https://www.instagram.com/a")})

    def test_meta_refresh_is_followed_and_checked(self):
        go = b'<html><meta HTTP-EQUIV="refresh" CONTENT="0;URL=%s"></html>'
        page = self.read({"https://a.gov.br/x": Fake(body=go % b"/novo"), "https://a.gov.br/novo": Fake(body=LAW.encode())})
        self.assertEqual(page["url"], "https://a.gov.br/novo")
        self.stop(4, {"https://a.gov.br/x": Fake(body=go % b"http://127.0.0.1/")})

    def local_server(self):
        """A server on this machine, standing for a private one. Returns its port and the requests it received."""
        hits = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                self.send_error(404)

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        direct = mock.patch.dict(os.environ, {"NO_PROXY": "*", "no_proxy": "*"})
        direct.start()
        self.addCleanup(direct.stop)
        return server.server_port, hits

    def test_private_connection_is_closed_before_the_request(self):
        port, hits = self.local_server()
        with mock.patch.object(kf.socket, "getaddrinfo", REAL_LOOKUP), self.assertRaises(kf.Stop) as e:
            kf.Reader()._get(f"http://127.0.0.1:{port}/secret")
        self.assertEqual((e.exception.code, hits), (4, []))

    def test_dns_rebinding(self):
        """The name answers with a public address each time it is checked, and with a private one when connecting."""
        port, hits = self.local_server()
        answers, asked = ["93.184.215.14", "93.184.215.14", "127.0.0.1"], []

        def lookup(host, port_, *args, **kwargs):
            asked.append((host, answers[len(asked)]))
            return [(kf.socket.AF_INET, kf.socket.SOCK_STREAM, 6, "", (asked[-1][1], port_ or 0))]

        with mock.patch.object(kf.socket, "getaddrinfo", lookup), self.assertRaises(kf.Stop) as e:
            kf.Reader(delay=0).open(f"http://rebind.example.com:{port}/secret")
        self.assertEqual(asked, [("rebind.example.com", a) for a in answers])
        self.assertEqual((e.exception.code, hits), (4, []))
        self.assertIn("led to a private address", str(e.exception))

    def test_output_says_who_checked_the_address(self):
        for env, words in (({"HTTPS_PROXY": "http://proxy.example:1", "NO_PROXY": "", "no_proxy": ""}, "NOT checked here"),
                           ({"NO_PROXY": "*", "no_proxy": "*"}, "direct; the address reached was checked")):
            with mock.patch.dict(os.environ, env):
                self.assertIn(words, self.read({"https://a.gov.br/x": Fake(body=LAW.encode())})["connection"])

    def test_real_law_table_with_struck_cells(self):
        """Page 120 of the consolidated CLT (art. 580): two revoked tables and the one that replaced them.

        Expected values were read by eye on the page image. The last rate of the second table, 0,01%,
        is NOT crossed out in the original, so it must not be marked."""
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "clt-art-580.pdf"), "rb") as f:
            page = self.read({"https://a.gov.br/x": Fake(body=f.read(), kind="application/pdf")})
        rows = [re.sub(r" *\.{4,}[ .]*", " ", x).replace("  |", " |").replace(" ]", "]") for x in page["text"] if " | " in x]
        rows = [re.sub(r"(?<! )\| ", " | ", x) for x in rows]
        old = lambda *cells: " | ".join(f"[STRUCK OUT: {c}]" for c in cells)
        self.assertEqual(rows, [
            old("Discrimina\u00e7\u00e3o", "Percentagem"),
            old("Capital at\u00e9 50 (cinq\u00fcenta) v\u00eazes o sal\u00e1rio m\u00ednimo fiscal", "0,5% do capital"),
            old("S\u00f4bre a parte do capital excedente de 50 (cinq\u00fcenta) v\u00eazes o sal\u00e1rio m\u00ednimo fiscal e at\u00e9 1.000 (mil) v\u00eazes", "0,1% do capital"),
            old("S\u00f4bre a parte do capital excedente de 1.000 (mil) v\u00eazes o sal\u00e1rio m\u00ednimo fiscal e at\u00e9 50.000 (cinq\u00fcenta mil) v\u00eazes", "0,05% do capital"),
            old("CLASSES DE CAPITAL", "AL\u00cdQUOTA"),
            old("1", "at\u00e9 60 vezes o maior valor de refer\u00eancia", "0.5%"),
            old("2", "acima de 60, at\u00e9 1.200 vezes o maior valor de ref\u00earencia", "0,1%"),
            old("3", "acima de 1.200, at\u00e9 60.000 vezes o maior valor de refer\u00eancia", "0,05%"),
            old("4", "acima de 60.000, at\u00e9 600.000 vezes o maior valor de refer\u00eancia") + " | 0,01%",
            "Classe de Capital | Al\u00edquota",
            "1. | at\u00e9 150 vezes o maior valor-de-refer\u00eancia | 0,8%",
            "2. | acima de 150 at\u00e9 1.500 vezes o maior valor-de-refer\u00eancia | 0,2%",
            "3. | acima de 1.500 at\u00e9 150.000 vezes o maior valor-de-refer\u00eancia | 0,1%",
            "4. | acima de 150.000 at\u00e9 800.000 vezes o maior valor-de-refer\u00eancia | 0,02%"])

    def test_page_styles_hide_and_strike(self):
        body = ("<head><style>.old, #o2 {text-decoration: line-through} p.no{display:none}"
                "@media print {.keep{display:none}}</style></head><body><p class=old>Art. 1 velho</p>"
                "<p id=o2>Art. 2 velho</p><p class=no>escondido</p><p class='keep'>texto que fica na pagina normal</p>")
        page = self.read({"https://a.gov.br/x": Fake(body=body.encode())})
        self.assertEqual(page["text"], ["[STRUCK OUT: Art. 1 velho]", "[STRUCK OUT: Art. 2 velho]",
                                        "texto que fica na pagina normal"])
        self.assertIn("9 characters hidden", page["report"]["warnings"][0])

    def test_table_of_a_law(self):
        body = ("<table><tr><th>Item</th><th>Valor</th></tr><tr><td><s>1</s></td><td><s>10</s></td></tr>"
                "<tr><td>1 novo</td><td>20 com texto suficiente</td></tr></table>")
        page = self.read({"https://a.gov.br/x": Fake(body=body.encode())})
        self.assertEqual(page["text"], ["Item | Valor", "[STRUCK OUT: 1] | [STRUCK OUT: 10]",
                                        "1 novo | 20 com texto suficiente"])

    def test_pdf_strike_is_not_confused_with_underline(self):
        draw = (b"BT /F1 12 Tf 50 700 Td (Art. 1 texto antigo riscado) Tj 0 -30 Td (Art. 1 texto novo sublinhado) Tj ET "
                b"50 703.5 140 0.7 re f 50 668.5 150 0.7 re f")
        pdf = (b"%%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
               b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 800]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
               b"4 0 obj<</Length %d>>stream\n%s\nendstream endobj\n"
               b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n" % (len(draw), draw))
        page = self.read({"https://a.gov.br/x": Fake(body=pdf, kind="application/pdf")})
        self.assertEqual(page["text"], ["[page 1]", "[STRUCK OUT: Art. 1 texto antigo riscado]", "Art. 1 texto novo sublinhado"])

    def test_pdf_viewer_page_leads_to_the_file(self):
        viewer = b'<body><a href="/d/lei.pdf/@@download/file">lei.pdf</a><div class="h-captcha"></div></body>'
        page = self.read({"https://a.gov.br/d/lei.pdf": Fake(body=viewer),
                          "https://a.gov.br/d/lei.pdf/@@download/file": Fake(body=LAW.encode())}, "https://a.gov.br/d/lei.pdf")
        self.assertTrue(page["url"].endswith("@@download/file"))

    def test_mostly_unread_page_is_flagged(self):
        body = b"<body><p>" + b"pouco texto " * 10 + b"</p><script>" + b"x" * 200000 + b"</script></body>"
        self.assertIn("NOT read", self.read({"https://a.gov.br/x": Fake(body=body)})["report"]["warnings"][0])

    def test_whole_article(self):
        lines = ["Art. 5\u00ba Um.", "[STRUCK OUT: Art. 6\u00ba Antigo.]", "Art. 6\u00ba - A regra nova:", "I - inciso;",
                 "- Par\u00e1grafo \u00fanico. Fim, conforme", "Cap\u00edtulo II desta lei e", "Art. 6\u00ba-A Outro.", "CAP\u00cdTULO II",
                 "DAS COISAS", "Art. 1.045. Mil."]
        self.assertEqual(kf.find_article(lines, "6"), lines[1:6])
        self.assertEqual(kf.find_article(["### Art. 53. Titulo."], "53"), ["### Art. 53. Titulo."])
        self.assertEqual(kf.find_article(lines, "art. 6-a"), lines[6:7])
        self.assertEqual(kf.find_article(lines, "1045"), lines[9:])
        self.assertEqual(kf.find_article(lines, "7"), [])
        with self.assertRaises(kf.Stop):
            kf.find_article(lines, "abc")

    def test_report_never_claims_validity(self):
        page = self.read({"https://a.gov.br/x": Fake(body=LAW.encode())})
        self.assertEqual(page["report"], {"legal_text": True, "struck_lines": 3, "change_notes": 0, "warnings": [],
                                          "in_force": "NOT CHECKED", "later_changes": "NOT CHECKED"})
        self.assertNotIn("in_force", kf.report(["uma noticia"], []))

    def test_find_ignores_accents(self):
        lines = ["um", "Prescrição", "tres", "quatro", "cinco"]
        self.assertEqual(kf.find_lines(lines, "prescricao", 1), ["um", "Prescrição", "tres"])
        self.assertEqual(kf.find_lines(lines, "nada", 1), [])

    def test_waits_between_requests(self):
        patch, _ = site({"https://a.gov.br/x": Fake(body=LAW.encode())})
        with patch, mock.patch.object(kf.time, "sleep") as sleep:
            r = kf.Reader()
            kf.read(r, "https://a.gov.br/x")
            kf.read(r, "https://a.gov.br/x")
        self.assertEqual(sleep.call_count, 1)


if __name__ == "__main__":
    unittest.main()
