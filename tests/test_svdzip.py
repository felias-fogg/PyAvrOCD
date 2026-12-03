"""
The test suite for svdzip: reading one MCU's register description out of the
SVD archive (or the checkout's svd/ folder), and exporting all of them
"""
#pylint: disable=missing-function-docstring
import os
import tempfile
import zipfile
from unittest import TestCase
from unittest.mock import patch

from pyavrocd import svdzip

SMALL = b"""<?xml version="1.0" encoding="utf-8"?>
<device>
  <name>ATtest</name>
  <peripherals>
    <peripheral>
      <name>WDT</name>
      <description>Watchdog Timer </description>
      <baseAddress>0x00800060</baseAddress>
      <registers>
        <register>
          <name>WDTCSR</name>
          <description>Watchdog Timer Control Register</description>
          <addressOffset>0x0</addressOffset>
          <size>0x8</size>
          <fields>
            <field>
              <name>WDE</name>
              <description>Watch Dog Enable</description>
              <bitRange>[3:3]</bitRange>
              <enumeratedValues>
                <enumeratedValue><name>OFF</name><description>Off</description><value>0</value></enumeratedValue>
                <enumeratedValue><name>ON</name><description>On</description><value>1</value></enumeratedValue>
              </enumeratedValues>
            </field>
          </fields>
        </register>
        <register>
          <name>SPARE</name>
          <addressOffset>0x1</addressOffset>
          <size>8</size>
        </register>
      </registers>
    </peripheral>
  </peripherals>
</device>
"""

class TestParse(TestCase):
    """From SVD text to the nested structure monitor.py reads"""

    def test_structure_and_types(self):
        d = svdzip.parse(SMALL)['device']
        self.assertEqual(d['name'], 'ATtest')
        p = d['peripherals']['peripheral']
        self.assertIsInstance(p, list)          # a list also when there is only one
        self.assertEqual((p[0]['name'], p[0]['description'], p[0]['baseAddress']),
                         ('WDT', 'Watchdog Timer', 0x800060))
        r = p[0]['registers']['register'][0]
        self.assertEqual((r['addressOffset'], r['size']), (0, 8))
        f = r['fields']['field'][0]
        self.assertEqual((f['name'], f['bitRange']), ('WDE', '[3:3]'))
        self.assertEqual([v['value'] for v in f['enumeratedValues']['enumeratedValue']], [0, 1])

    def test_register_without_fields_and_description(self):
        r = svdzip.parse(SMALL)['device']['peripherals']['peripheral'][0]['registers']['register'][1]
        self.assertNotIn('fields', r)       # monitor.py relies on 'fields' being absent
        self.assertEqual((r['description'], r['size']), ('', 8))


class TestRead(TestCase):
    """Reading and exporting, from an archive made up for the test"""

    def setUp(self):
        svdzip.read.cache_clear()
        self.addCleanup(svdzip.read.cache_clear)
        self.tmp = tempfile.TemporaryDirectory()        # pylint: disable=consider-using-with
        self.addCleanup(self.tmp.cleanup)
        self.archive = os.path.join(self.tmp.name, "svd.zip")
        with zipfile.ZipFile(self.archive, "w") as z:
            z.writestr("attest.svd", SMALL)
            z.writestr("LICENSE", "Apache-2.0")
            z.writestr("../outside.svd", SMALL)          # never written out by export

    def test_read_from_archive(self):
        self.assertEqual(svdzip.read('ATtest', self.archive)['device']['name'], 'ATtest')

    def test_unknown_device(self):
        self.assertIsNone(svdzip.read('atmega9999', self.archive))

    def test_no_source_at_all(self):
        with patch('pyavrocd.svdzip.source', return_value=None):
            self.assertIsNone(svdzip.read('attest'))

    def test_read_once(self):
        with patch('pyavrocd.svdzip.parse', wraps=svdzip.parse) as parse:
            svdzip.read('attest', self.archive)
            svdzip.read('attest', self.archive)
        self.assertEqual(parse.call_count, 1)

    def test_export_from_archive(self):
        target = os.path.join(self.tmp.name, "with blank", "svd")
        written = svdzip.export(target, self.archive)
        self.assertEqual(sorted(os.path.basename(w) for w in written), ['LICENSE', 'attest.svd'])
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "with blank", "outside.svd")))
        with open(os.path.join(target, "attest.svd"), "rb") as f:
            self.assertEqual(f.read(), SMALL)

    def test_export_without_source(self):
        with patch('pyavrocd.svdzip.source', return_value=None):
            with self.assertRaises(FileNotFoundError):
                svdzip.export(os.path.join(self.tmp.name, "x"))


class TestCheckout(TestCase):
    """The checkout's svd/ folder stands in for an archive that has not been built"""

    def setUp(self):
        svdzip.read.cache_clear()
        self.addCleanup(svdzip.read.cache_clear)

    def test_source_prefers_the_archive(self):
        with patch('pyavrocd.svdzip.os.path.isfile', return_value=True):
            self.assertEqual(svdzip.source(), svdzip.archive_path())

    def test_folder_when_no_archive(self):
        with patch('pyavrocd.svdzip.archive_path', return_value="/nonexistent/svd.zip"):
            self.assertEqual(svdzip.source(), svdzip.checkout_folder())
            wdtcsr = [r for p in svdzip.read('atmega328p')['device']['peripherals']['peripheral']
                      for r in p['registers']['register'] if r['name'] == 'WDTCSR'][0]
        # WDP has the mask 0x27: two pieces, not one field across WDE and WDCE
        fields = {f['name']: f['bitRange'] for f in wdtcsr['fields']['field']}
        self.assertEqual((fields['WDP2_0'], fields['WDP3'], fields['WDE']), ('[2:0]', '[5:5]', '[3:3]'))
        self.assertNotIn('WDP', fields)

    def test_export_from_folder_leaves_the_script_out(self):
        with patch('pyavrocd.svdzip.archive_path', return_value="/nonexistent/svd.zip"), \
             tempfile.TemporaryDirectory() as tmp:
            names = {os.path.basename(w) for w in svdzip.export(tmp)}
        self.assertIn('atmega328p.svd', names)
        self.assertIn('LICENSE', names)
        self.assertNotIn('gensvd.py', names)
