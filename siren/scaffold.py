# -*- coding: utf-8 -*-
"""
Generate small, opinionated Python file/project skeletons.

Usage:
    siren-scaffold script my_tool
    siren-scaffold package my_package
    siren-scaffold class Widget
    siren-scaffold dataclass Point
    siren-scaffold test Widget
    siren-scaffold django-views Pedido
"""
from __future__ import print_function

import argparse
import io
import os
import re
import sys

from ._cli import banner
from ._output import safe_print

try:
    text_type = unicode  # Python 2
except NameError:
    text_type = str  # Python 3

SCRIPT_TEMPLATE = '''# -*- coding: utf-8 -*-
"""{name}"""


def main():
    pass


if __name__ == "__main__":
    main()
'''

PACKAGE_INIT_TEMPLATE = ""

PACKAGE_MODULE_TEMPLATE = '''# -*- coding: utf-8 -*-
"""Core module for {name}."""
'''

PACKAGE_TEST_TEMPLATE = '''# -*- coding: utf-8 -*-
import unittest


class Test{class_name}(unittest.TestCase):
    def test_placeholder(self):
        self.assertTrue(True)


if __name__ == "__main__":
    unittest.main()
'''

CLASS_TEMPLATE = '''# -*- coding: utf-8 -*-


class {class_name}(object):
    def __init__(self):
        pass
'''

DATACLASS_TEMPLATE = '''# -*- coding: utf-8 -*-
"""Plain-Python value object (avoids the dataclasses module, Python 3.7+ only)."""


class {class_name}(object):
    def __init__(self, *args, **kwargs):
        pass

    def __repr__(self):
        return "{class_name}()"

    def __eq__(self, other):
        return isinstance(other, {class_name}) and self.__dict__ == other.__dict__

    def __ne__(self, other):
        return not self.__eq__(other)
'''

TEST_TEMPLATE = '''# -*- coding: utf-8 -*-
import unittest


class Test{class_name}(unittest.TestCase):
    def test_placeholder(self):
        self.assertTrue(True)


if __name__ == "__main__":
    unittest.main()
'''


DJANGO_VIEWS_TEMPLATE = '''# -*- coding: utf-8 -*-
"""Class-based views for {class_name}: list, detail, create, update, delete."""
try:
    from django.urls import reverse_lazy
except ImportError:  # Django < 1.10
    from django.core.urlresolvers import reverse_lazy
from django.views import generic

from .models import {class_name}


class {class_name}ListView(generic.ListView):
    model = {class_name}
    ordering = ["-pk"]  # newest first; pagination needs a fixed order
    paginate_by = 20


class {class_name}DetailView(generic.DetailView):
    model = {class_name}


class {class_name}CreateView(generic.CreateView):
    model = {class_name}
    fields = "__all__"
    success_url = reverse_lazy("{snake}_list")


class {class_name}UpdateView(generic.UpdateView):
    model = {class_name}
    fields = "__all__"
    success_url = reverse_lazy("{snake}_list")


class {class_name}DeleteView(generic.DeleteView):
    model = {class_name}
    success_url = reverse_lazy("{snake}_list")


# Templates these views render, in <app>/templates/<app>/:
#   {model_name}_list.html, {model_name}_detail.html,
#   {model_name}_form.html (create and update), {model_name}_confirm_delete.html
#
# Routes for urls.py. url() works up to Django 3.2; on 2.0+ re_path() takes
# the same arguments, and on 4.0+ it's the one to use.
#
# from django.conf.urls import url
#
# from .{module} import (
#     {class_name}CreateView,
#     {class_name}DeleteView,
#     {class_name}DetailView,
#     {class_name}ListView,
#     {class_name}UpdateView,
# )
#
# urlpatterns = [
#     url(r"^{slug}/$", {class_name}ListView.as_view(), name="{snake}_list"),
#     url(r"^{slug}/new/$", {class_name}CreateView.as_view(), name="{snake}_create"),
#     url(r"^{slug}/(?P<pk>\\d+)/$", {class_name}DetailView.as_view(), name="{snake}_detail"),
#     url(r"^{slug}/(?P<pk>\\d+)/edit/$", {class_name}UpdateView.as_view(), name="{snake}_update"),
#     url(r"^{slug}/(?P<pk>\\d+)/delete/$", {class_name}DeleteView.as_view(), name="{snake}_delete"),
# ]
'''


def _snake_name(class_name):
    """ItemPedido -> item_pedido, HTTPCliente -> http_cliente."""
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", class_name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s).lower()


def _class_name(name):
    # Capitalize only the first letter of each part - str.capitalize()
    # also *lowercases* the rest, which mangles an already-cased name
    # like "IssoEhUmaClasse" into "Issoehumaclasse".
    parts = name.replace("-", "_").split("_")
    return "".join(part[0].upper() + part[1:] for part in parts if part)


def _write(path, content):
    if os.path.exists(path):
        raise IOError("Refusing to overwrite existing file: {}".format(path))
    if not isinstance(content, text_type):
        content = content.decode("utf-8")
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def scaffold_script(name, base_path):
    path = os.path.join(base_path, "{}.py".format(name))
    _write(path, SCRIPT_TEMPLATE.format(name=name))
    return [path]


def scaffold_package(name, base_path):
    pkg_dir = os.path.join(base_path, name)
    tests_dir = os.path.join(pkg_dir, "tests")

    if os.path.exists(pkg_dir):
        raise IOError("Refusing to overwrite existing directory: {}".format(pkg_dir))

    os.makedirs(tests_dir)

    created = []
    created.append(_write(os.path.join(pkg_dir, "__init__.py"), PACKAGE_INIT_TEMPLATE))
    created.append(_write(os.path.join(pkg_dir, "core.py"), PACKAGE_MODULE_TEMPLATE.format(name=name)))
    created.append(_write(os.path.join(tests_dir, "__init__.py"), PACKAGE_INIT_TEMPLATE))
    created.append(_write(
        os.path.join(tests_dir, "test_core.py"),
        PACKAGE_TEST_TEMPLATE.format(class_name=_class_name(name)),
    ))
    return created


def scaffold_class(name, base_path):
    class_name = _class_name(name)
    path = os.path.join(base_path, "{}.py".format(name.lower()))
    _write(path, CLASS_TEMPLATE.format(class_name=class_name))
    return [path]


def scaffold_dataclass(name, base_path):
    class_name = _class_name(name)
    path = os.path.join(base_path, "{}.py".format(name.lower()))
    _write(path, DATACLASS_TEMPLATE.format(class_name=class_name))
    return [path]


def scaffold_test(name, base_path):
    class_name = _class_name(name)
    path = os.path.join(base_path, "test_{}.py".format(name.lower()))
    _write(path, TEST_TEMPLATE.format(class_name=class_name))
    return [path]


def scaffold_django_views(name, base_path):
    class_name = _class_name(name)
    snake = _snake_name(class_name)
    module = "{}_views".format(snake)
    path = os.path.join(base_path, "{}.py".format(module))
    _write(path, DJANGO_VIEWS_TEMPLATE.format(
        class_name=class_name,
        snake=snake,
        slug=snake.replace("_", "-"),
        model_name=class_name.lower(),
        module=module,
    ))
    return [path]


TEMPLATES = {
    "script": scaffold_script,
    "django-views": scaffold_django_views,
    "package": scaffold_package,
    "class": scaffold_class,
    "dataclass": scaffold_dataclass,
    "test": scaffold_test,
}


def generate(template, name, base_path="."):
    if template not in TEMPLATES:
        raise ValueError("Unknown template: {}. Choose from: {}".format(
            template, ", ".join(sorted(TEMPLATES))
        ))
    return TEMPLATES[template](name, base_path)


def main():
    parser = argparse.ArgumentParser(prog="siren-scaffold")
    parser.add_argument("template", choices=sorted(TEMPLATES))
    parser.add_argument("name")
    parser.add_argument("--path", default=".", help="Directory to generate into (default: current directory)")
    args = parser.parse_args()

    try:
        created = generate(args.template, args.name, args.path)
    except (IOError, OSError, ValueError) as e:
        safe_print(banner("SCAFFOLD", "Error: {}".format(e)))
        sys.exit(1)

    safe_print(banner("SCAFFOLD", "created {} file(s):".format(len(created))))
    for path in created:
        safe_print(banner("SCAFFOLD", "  {}".format(path)))


if __name__ == "__main__":
    main()
