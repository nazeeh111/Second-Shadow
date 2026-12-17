import unittest

from . import ranges


def fixture(extra):
    cols = []
    for title, n in ranges.EXPECTED.items():
        cols.append(
            f"<Field_Character><field_number>{n}</field_number><name>{title}</name>{extra.get(n, '')}</Field_Character>"
        )
    return (
        "<test><Record_Character>" + "".join(cols) + "</Record_Character></test>"
    ).encode()


class RangeCheck(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(ranges.identify(fixture({})), {})
        self.assertEqual(
            ranges.identify(
                fixture(
                    {
                        1: "<scaling_factor>1.00</scaling_factor>",
                        4: "<Special_Constants><missing_constant>-99</missing_constant></Special_Constants>",
                    }
                )
            ),
            {},
        )

    def test_label_range(self):
        xml = fixture(
            {
                4: "<Special_Constants><valid_maximum>2</valid_maximum></Special_Constants>",
                15: "<Special_Constants><valid_minimum>0</valid_minimum></Special_Constants>",
                8: "<value_offset>0.25</value_offset>",
            }
        )
        self.assertEqual(
            ranges.identify(xml),
            {
                4: {"valid_maximum": "2"},
                15: {"valid_minimum": "0"},
                8: {"offset": "0.25", "factor": "1"},
            },
        )
        self.assertRaises(
            ValueError, ranges.identify, xml.replace(b"normalized signal", b"bogus")
        )
