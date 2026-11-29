"""F0 das contas (DESENHO-ACESSO): base do usuário com caminho injetado, isolamento entre bases e
exportação completa por cópia do SQLite. Usa só arquivos temporários; não toca em data/."""
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import userdata  # noqa: E402


class BaseDoUsuario(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.a = self.dir / "a" / "user.db"
        self.b = self.dir / "b" / "user.db"

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_caminho_injetado_cria_o_esquema_no_lugar_certo(self):
        con = userdata.connect(self.a)
        try:
            self.assertTrue(self.a.exists())
            tabelas = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
            self.assertIn("notes", tabelas)
        finally:
            con.close()

    def test_sem_caminho_usa_a_base_padrao(self):
        self.assertEqual(userdata.USER_DB.name, "user.db")

    def test_duas_bases_nao_se_misturam(self):
        con = userdata.connect(self.a)
        try:
            userdata.create_note(con, {"book": 43, "chapter": 3, "verse": 16, "body": "nota só da base A"})
            con.commit()
        finally:
            con.close()
        con = userdata.connect(self.b)
        try:
            self.assertEqual(con.execute("select count(*) from notes").fetchone()[0], 0)
        finally:
            con.close()
        con = userdata.connect(self.a)
        try:
            self.assertEqual(con.execute("select count(*) from notes").fetchone()[0], 1)
        finally:
            con.close()

    def test_exportacao_completa_reabre_com_o_mesmo_conteudo(self):
        con = userdata.connect(self.a)
        try:
            userdata.create_note(con, {"book": 43, "chapter": 3, "verse": 16, "body": "amor de Deus"})
            con.commit()
        finally:
            con.close()
        destino = self.dir / "export" / "user-export.db"
        userdata.backup_to(destino, path=self.a)
        self.assertTrue(destino.exists())
        copia = sqlite3.connect(destino)
        try:
            self.assertEqual(copia.execute("select body from notes").fetchall(), [("amor de Deus",)])
            self.assertEqual(copia.execute("pragma integrity_check").fetchone()[0], "ok")
        finally:
            copia.close()

    def test_exportacao_nao_sobrescreve_arquivo_existente(self):
        con = userdata.connect(self.a)
        con.close()
        destino = self.dir / "existente.db"
        destino.write_bytes(b"outro")
        with self.assertRaises(ValueError):
            userdata.backup_to(destino, path=self.a)
        self.assertEqual(destino.read_bytes(), b"outro")


if __name__ == "__main__":
    unittest.main()
