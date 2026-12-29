# -*- coding: utf-8 -*-
import io
import os
import shutil
import tempfile
import textwrap
import unittest

from siren import imports


def organize(source, local=(), line_length=79, **options):
    root = tempfile.mkdtemp()
    try:
        for name in local:
            os.makedirs(os.path.join(root, name))
            open(os.path.join(root, name, "__init__.py"), "w").close()
        result, reason = imports.organize(textwrap.dedent(source), [root], line_length, **options)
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
        result, _ = organize("from foo import bar, Baz, QUX, alpha\n")
        self.assertEqual(result, "from foo import QUX, Baz, alpha, bar\n")

    def test_as_imports_keep_their_own_line(self):
        result, _ = organize("from foo import bar, alpha as a\nfrom foo import baz\nfrom foo import alpha as a\n")
        self.assertEqual(result, "from foo import alpha as a\nfrom foo import bar, baz\n")

    def test_try_except_import_moves_as_a_unit(self):
        result, reason = organize("""\
            from django.db.models import Q
            from shop import utils
            try:
                from django.utils.translation import ugettext as _
            except:
                # django 4.2.x import
                from django.utils.translation import gettext as _
            import decimal
            import copy

            class Foo(object):
                pass
        """, local=["shop"])
        self.assertIsNone(reason)
        self.assertEqual(result, textwrap.dedent("""\
            import copy
            import decimal

            from django.db.models import Q
            try:
                from django.utils.translation import ugettext as _
            except:
                # django 4.2.x import
                from django.utils.translation import gettext as _

            from shop import utils

            class Foo(object):
                pass
        """))

    def test_try_with_other_code_ends_the_block(self):
        source = "import sys\nimport os\ntry:\n    import json\nexcept ImportError:\n    json = None\nimport re\n"
        result, reason = organize(source)
        self.assertIsNone(reason)
        self.assertEqual(result, "import os\nimport sys\ntry:\n    import json\nexcept ImportError:\n    json = None\nimport re\n")

    def test_section_headings_written_once_and_replaced_across_languages(self):
        headings = {"stdlib": "Standard library", "third_party": "Third party"}
        result, _ = organize("import django\nimport os\n", headings=headings)
        self.assertEqual(result, "# Standard library\nimport os\n\n# Third party\nimport django\n")
        self.assertEqual(organize(result, headings=headings)[0], result)
        pt = {"stdlib": u"Biblioteca padrão", "third_party": u"Terceiros"}
        switched, _ = organize(result, headings=pt, strip_headings=["Standard library", "Third party"])
        self.assertEqual(switched, u"# Biblioteca padrão\nimport os\n\n# Terceiros\nimport django\n")

    def test_file_with_group_comments_on_request_and_kept_after(self):
        folder = tempfile.mkdtemp()
        try:
            path = os.path.join(folder, "views.py")

            def run(text, **options):
                with io.open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                imports.organize_file(path, **options)
                with io.open(path, encoding="utf-8") as f:
                    return f.read()

            plain = u"import nolib\nimport os\n"
            with_comments = u"# Biblioteca padr\xe3o\nimport os\n\n# Terceiros\nimport nolib\n"
            self.assertEqual(run(plain), u"import os\n\nimport nolib\n")
            self.assertEqual(run(plain, comments="pt"), with_comments)
            self.assertEqual(run(with_comments), with_comments)
            self.assertEqual(run(with_comments + u"import abc\n"), with_comments.replace(u"import os", u"import abc\nimport os"))
            self.assertTrue(run(with_comments, comments="en").startswith(u"# Standard library\n"))
        finally:
            shutil.rmtree(folder, True)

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
        # The try/except only imports, so it joins the block, sorted as "json".
        self.assertTrue(result.startswith(
            "try:\n    import json\nexcept ImportError, e:\n    import simplejson as json\nimport os\nimport sys\n\ndef f():\n"
        ), result)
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

    def _sections_in(self, files, target, source):
        """The import groups of `target` in a project with these files."""
        root = tempfile.mkdtemp()
        try:
            for name in files + [target]:
                path = os.path.join(root, *name.split("/"))
                if not os.path.isdir(os.path.dirname(path)):
                    os.makedirs(os.path.dirname(path))
                open(path, "w").close()
            path = os.path.join(root, *target.split("/"))
            text, _ = imports.organize(
                source, imports.source_roots(path, root), nearby=imports.nearby_folders(path, root))
            return text.strip().split("\n\n")
        finally:
            shutil.rmtree(root, True)

    def test_apps_of_the_project_wherever_they_are(self):
        source = "from apps.cauth.models import User\nimport nolib\n"
        for files, target in [
            (["manage.py", "src/apps/cauth/models.py"], "src/apps/cauth/views.py"),
            (["manage.py", "config/__init__.py", "src/apps/cauth/models.py"], "config/urls.py"),
            (["back/requirements.txt", "back/apps/cauth/models.py"], "back/apps/cauth/views.py"),
            (["back/manage.py", "back/apps/cauth/models.py"], "scratch.py"),
        ]:
            self.assertEqual(
                self._sections_in(files, target, source),
                ["import nolib", "from apps.cauth.models import User"], (files, target))

    def test_apps_folder_added_to_sys_path_by_the_settings(self):
        files = ["manage.py", "config/__init__.py", "apps/cauth/models.py"]
        self.assertEqual(
            self._sections_in(files, "config/urls.py", "from cauth.models import User\nimport nolib\n"),
            ["import nolib", "from cauth.models import User"])

    def test_a_module_inside_a_package_does_not_hide_a_library(self):
        files = ["manage.py", "shop/__init__.py", "shop/nolib.py", "shop/api/__init__.py"]
        self.assertEqual(
            self._sections_in(files, "shop/api/views.py", "from shop import x\nimport nolib\n"),
            ["import nolib", "from shop import x"])


if __name__ == "__main__":
    unittest.main()
