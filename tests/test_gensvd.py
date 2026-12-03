"""
The test suite for the splitting of scattered bitfields in svd/gensvd.py: an
SVD field has to be one run of bits, an ATDF mask need not be (WDP is 0x27)
"""
#pylint: disable=missing-function-docstring
import importlib.util
import os
import tempfile
from unittest import TestCase

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("gensvd", os.path.join(HERE, "..", "svd", "gensvd.py"))
gensvd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gensvd)

ATDF = """<?xml version="1.0"?>
<avr-tools-device-file>
  <modules>
    <module name="WDT">
      <register-group name="WDT">
        <register name="WDTCSR" offset="0x60" size="1">
          <bitfield caption="Watchdog Timer Prescaler Bits" mask="0x27" name="WDP" values="WDP_VALUES"/>
          <bitfield caption="Watch Dog Enable" mask="0x08" name="WDE"/>
        </register>
      </register-group>
    </module>
  </modules>
</avr-tools-device-file>
"""

SVD = """        <register>
          <name>WDTCSR</name>
          <fields>
            <field>
              <name>WDP</name>
              <description>Watchdog Timer Prescaler Bits</description>
              <bitRange>[5:0]</bitRange>
              <access>read-write</access>
              <writeConstraint>
                <useEnumeratedValues>true</useEnumeratedValues>
              </writeConstraint>
              <enumeratedValues>
                <enumeratedValue>
                  <name>OSCILLATOR_CYCLES_2K</name>
                  <value>0</value>
                </enumeratedValue>
              </enumeratedValues>
            </field>
            <field>
              <name>WDE</name>
              <description>Watch Dog Enable</description>
              <bitRange>[3:3]</bitRange>
              <access>read-write</access>
            </field>
          </fields>
        </register>
"""

class TestSplit(TestCase):
    """Scattered masks found in the ATDF, and the fields cut into runs"""

    def test_runs(self):
        self.assertEqual(gensvd.runs(0x27), [(0, 2), (5, 5)])
        self.assertEqual(gensvd.runs(0xb0), [(4, 5), (7, 7)])
        self.assertEqual(gensvd.runs(0x08), [(3, 3)])

    def test_scattered_masks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ATtest.atdf")
            with open(path, "w", encoding="utf-8") as f:
                f.write(ATDF)
            self.assertEqual(gensvd.scattered_masks(path), {("WDTCSR", "WDP"): 0x27})

    def test_split(self):
        svd, count = gensvd.split_scattered_fields(SVD, {("WDTCSR", "WDP"): 0x27})
        self.assertEqual(count, 1)
        self.assertIn("<name>WDP2_0</name>", svd)
        self.assertIn("<bitRange>[2:0]</bitRange>", svd)
        self.assertIn("<description>Watchdog Timer Prescaler Bits (bits 2..0 of WDP)</description>", svd)
        self.assertIn("<name>WDP3</name>", svd)
        self.assertIn("<bitRange>[5:5]</bitRange>", svd)
        self.assertIn("<description>Watchdog Timer Prescaler Bits (bit 3 of WDP)</description>", svd)
        self.assertNotIn("<name>WDP</name>", svd)
        self.assertNotIn("enumeratedValue", svd)            # they belong to the whole field
        self.assertNotIn("writeConstraint", svd)
        self.assertIn("<name>WDE</name>", svd)               # the others stay as they are
        self.assertEqual(svd.count("<access>read-write</access>"), 3)

    def test_split_is_idempotent(self):
        once, _ = gensvd.split_scattered_fields(SVD, {("WDTCSR", "WDP"): 0x27})
        twice, count = gensvd.split_scattered_fields(once, {("WDTCSR", "WDP"): 0x27})
        self.assertEqual((twice, count), (once, 0))

    def test_other_register_untouched(self):
        self.assertEqual(gensvd.split_scattered_fields(SVD, {("OTHER", "WDP"): 0x27}), (SVD, 0))
