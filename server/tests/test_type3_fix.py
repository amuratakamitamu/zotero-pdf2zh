import unittest

from utils.type3_fix import _rewrite


class Type3FixTest(unittest.TestCase):
    def test_unflips_tm_and_td_for_flipped_type3_fonts(self):
        src = (b"BT /F8 1 Tf 10 0 0 10 50 700 Tm (a)Tj "
               b"/T1 1 Tf 0.24 0 0 -0.24 60 700 Tm (k)Tj 12 -6.5 TD (j)Tj "
               b"/F8 1 Tf 10 0 0 10 70 700 Tm (b)Tj ET")
        self.assertEqual(
            _rewrite(src, {b"T1"}),
            b"BT /F8 1 Tf 10 0 0 10 50 700 Tm (a)Tj "
            b"/T1 1 Tf 0.24 0 0 0.24 60 700 Tm (k)Tj 12 6.5 TD (j)Tj "
            b"/F8 1 Tf 10 0 0 10 70 700 Tm (b)Tj ET",
        )

    def test_leaves_stream_alone_when_normal_font_is_drawn_flipped(self):
        src = b"BT /T1 1 Tf 0.24 0 0 -0.24 60 700 Tm (k)Tj /F8 1 Tf (b)Tj ET"
        self.assertIsNone(_rewrite(src, {b"T1"}))

    def test_no_change_without_flipped_text(self):
        self.assertIsNone(_rewrite(b"BT /F8 1 Tf 10 0 0 10 5 5 Tm (a)Tj ET", {b"T1"}))


if __name__ == "__main__":
    unittest.main()
