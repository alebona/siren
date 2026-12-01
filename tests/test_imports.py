# -*- coding: utf-8 -*-
import os
import shutil
import tempfile
import textwrap
import unittest

from siren import imports


def organize(source, local=(), line_length=79):
    root = tempfile.mkdtemp()
    try:
        for name in local:
            os.makedirs(os.path.join(root, name))
            open(os.path.join(root, name, "__init__.py"), "w").close()
        result, reason = imports.organize(textwrap.dedent(source), [root], line_length)
        return result, reason
    finally:
        shutil.rmtree(root, True)


class TestOrganizeImports(unittest.TestCase):
    def test_groups_sorts_and_separates_sections(self):
        result, reason = organize("""\
            from .forms import PedidoForm
            from loja.utils import formatar_preco
            from django.http import JsonResponse
            import sys
            from __future__ import print_function
            import os
            from datetime import datetime
            from django.db import models
            from django.http import HttpResponse

            def view():
                pass
        """, local=["loja"])

        self.assertIsNone(reason)
        self.assertEqual(result, textwrap.dedent("""\
            from __future__ import print_function

            import os
            import sys
            from datetime import datetime

            from django.db import models
            from django.http import HttpResponse, JsonResponse

            from loja.utils import formatar_preco

            from .forms import PedidoForm

            def view():
                pass
        """))

    def test_already_organized_is_unchanged(self):
        source = "import os\nimport sys\n\nimport django\n\nx = 1\n"
        result, reason = organize(source)
        self.assertEqual(result, source)
        self.assertIsNone(reason)

    def test_module_dunders_before_the_imports_stay(self):
        source = '"""Doc."""\n__author__ = "Ana"\n__version__ = "1.0"\n\nimport sys\nimport os\n'
        result, reason = organize(source)
        self.assertIsNone(reason)
        self.assertEqual(result, '"""Doc."""\n__author__ = "Ana"\n__version__ = "1.0"\n\nimport os\nimport sys\n')

    def test_code_before_the_imports_is_reported(self):
        source = "x = 1\nimport sys\nimport os\n"
        result, reason = organize(source)
        self.assertEqual(result, source)
        self.assertIn("line 1 comes before the first one, at line 2", reason)

    def test_no_imports_is_nothing_to_do(self):
        result, reason = organize("x = 1\n")
        self.assertEqual(result, "x = 1\n")
        self.assertIsNone(reason)

    def test_splits_multiple_imports_and_dedupes(self):
        result, _ = organize("import sys, os\nimport os\nfrom os import path\nfrom os import path, sep\n")
        self.assertEqual(result, "import os\nimport sys\nfrom os import path, sep\n")

    def test_names_ordered_constants_classes_functions(self):
        result, _ = organize("from foo import bar, Baz, QUX, alpha as a\n")
        self.assertEqual(result, "from foo import QUX, Baz, alpha as a, bar\n")

    def test_wraps_long_from_imports(self):
        result, _ = organize(
            "from django.http import HttpResponse, JsonResponse, HttpResponseRedirect, Http404\n",
            line_length=60,
        )
        self.assertEqual(result, textwrap.dedent("""\
            from django.http import (
                Http404,
                HttpResponse,
                HttpResponseRedirect,
                JsonResponse,
            )
        """))

    def test_rejoins_wrapped_import_that_now_fits(self):
        result, _ = organize("from os import (\n    path,\n    sep,\n)\n")
        self.assertEqual(result, "from os import path, sep\n")

    def test_comments_move_with_their_import(self):
        result, _ = organize("""\
            # -*- coding: utf-8 -*-
            \"\"\"Docstring stays.\"\"\"
            # header comment stays
            import sys  # needed for argv
            # the os module
            import os
        """)
        self.assertEqual(result, textwrap.dedent("""\
            # -*- coding: utf-8 -*-
            \"\"\"Docstring stays.\"\"\"
            # header comment stays
            # the os module
            import os
            import sys  # needed for argv
        """))

    def test_only_the_top_block_and_python2_syntax_elsewhere(self):
        source = textwrap.dedent("""\
            import sys
            import os

            try:
                import json
            except ImportError, e:
                import simplejson as json

            def f():
                import zlib
                print "ok"
        """)
        result, reason = organize(source)
        self.assertIsNone(reason)
        self.assertTrue(result.startswith("import os\nimport sys\n\ntry:\n"))
        self.assertIn("except ImportError, e:", result)
        self.assertIn('    print "ok"', result)

    def test_python2_stdlib_modules(self):
        result, _ = organize("import django\nimport urllib2\nimport ConfigParser\n")
        self.assertEqual(result, "import ConfigParser\nimport urllib2\n\nimport django\n")

    def test_leaves_file_alone_with_comment_inside_parentheses(self):
        source = "from os import (\n    path,  # the path module\n    sep,\n)\nimport sys\n"
        result, reason = organize(source)
        self.assertEqual(result, source)
        self.assertIn("comment inside an import", reason)

    def test_isort_skip_is_respected(self):
        source = "import sys\nimport os  # isort:skip\n"
        result, reason = organize(source)
        self.assertEqual(result, source)
        self.assertIn("isort", reason)

    def test_keeps_crlf_line_endings(self):
        # Called directly: textwrap.dedent would turn the blank "\r\n" into "\n".
        result, _ = imports.organize("import sys\r\nimport os\r\n\r\nx = 1\r\n")
        self.assertEqual(result, "import os\r\nimport sys\r\n\r\nx = 1\r\n")

    def test_relative_imports_last(self):
        result, _ = organize("from .models import Pedido\nfrom . import views\nimport os\n")
        self.assertEqual(result, "import os\n\nfrom . import views\nfrom .models import Pedido\n")

    def test_source_roots_find_django_project(self):
        root = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(root, "src", "loja", "views"))
            open(os.path.join(root, "src", "manage.py"), "w").close()
            for d in ("loja", os.path.join("loja", "views")):
                open(os.path.join(root, "src", d, "__init__.py"), "w").close()
            path = os.path.join(root, "src", "loja", "views", "pedido.py")
            roots = imports.source_roots(path, workspace=root)
            self.assertIn(os.path.join(root, "src"), roots)
        finally:
            shutil.rmtree(root, True)


if __name__ == "__main__":
    unittest.main()
