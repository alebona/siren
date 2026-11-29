# -*- coding: utf-8 -*-
"""siren() on tables and arrays, with stand-ins for pandas/numpy so these
run without them (and on Python 2.7)."""
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from siren import core


class _Head(object):
    def __init__(self, text):
        self.text = text

    def to_string(self):
        return self.text


class FakeDataFrame(object):
    def __init__(self, rows, columns):
        self.shape = (rows, len(columns))
        self.columns = columns

    def head(self, n):
        return _Head("   " + "  ".join(self.columns) + "\n0  ...")


FakeDataFrame.__module__ = "pandas.core.frame"
FakeDataFrame.__name__ = "DataFrame"


class FakeSeries(object):
    name = "preco"
    dtype = "float64"

    def __len__(self):
        return 1250

    def head(self, n):
        return _Head("0    19.9\n1    25.0")


FakeSeries.__module__ = "pandas.core.series"
FakeSeries.__name__ = "Series"


class FakeArray(object):
    shape = (3, 4)
    dtype = "float64"

    def __repr__(self):
        return "array([[0., 0., 0., 0.], ...])"


FakeArray.__module__ = "numpy"
FakeArray.__name__ = "ndarray"


class TestDataDisplay(unittest.TestCase):
    def setUp(self):
        fd, self.events = tempfile.mkstemp(suffix=".jsonl")
        os.close(fd)
        self.env = mock.patch.dict(os.environ, {core.EDITOR_EVENTS_ENV: self.events})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        os.remove(self.events)

    def _event(self):
        with io.open(self.events, encoding="utf-8") as f:
            return json.loads(f.readlines()[-1])

    def test_dataframe_summary_and_preview(self):
        vendas = FakeDataFrame(1250, ["data", "produto", "qtd", "preco"])
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertIs(core.siren(vendas), vendas)
        event = self._event()
        self.assertEqual(event["summary"], u"DataFrame 1,250 rows × 4 columns: data, produto, qtd, preco")
        self.assertIn("data  produto  qtd  preco", event["value"])
        self.assertIn(u"… 1,240 more rows", event["value"])
        self.assertIn("DataFrame 1,250 rows", out.getvalue())

    def test_many_columns_are_shortened(self):
        wide = FakeDataFrame(5, ["c%d" % i for i in range(12)])
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            core.siren(wide)
        self.assertTrue(self._event()["summary"].endswith(u"c6, c7, …"))

    def test_series(self):
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            core.siren(FakeSeries())
        self.assertEqual(self._event()["summary"], "Series 'preco' 1,250 values (float64)")

    def test_ndarray(self):
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            core.siren(FakeArray())
        event = self._event()
        self.assertEqual(event["summary"], "ndarray shape (3, 4) float64")
        self.assertIn("array([[", event["value"])

    def test_plain_values_have_no_summary(self):
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            core.siren({"a": 1})
        self.assertNotIn("summary", self._event())


if __name__ == "__main__":
    unittest.main()
