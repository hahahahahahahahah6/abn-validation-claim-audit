import contextlib
import io
import json
from pathlib import Path
import re
import tempfile
import unittest

from abn_validation_claim_audit.audit import audit, claims, evidence, main, prose
from abn_validation_claim_audit.phrases import ABNVALIDATION, NOABNVALIDATION, GENERIC_NAMES, README_PROSE_BAN


class AuditTests(unittest.TestCase):
    def test_lists(self):
        self.assertEqual((len(set(ABNVALIDATION)), len(set(NOABNVALIDATION)), len(set(GENERIC_NAMES))), (50, 24, 24))
        for name in GENERIC_NAMES:
            self.assertIn(name.replace('_', ' '), ABNVALIDATION)
        for phrase in NOABNVALIDATION:
            self.assertTrue(any(yes in phrase for yes in ABNVALIDATION))
        self.assertEqual(list(README_PROSE_BAN), list(ABNVALIDATION) + list(NOABNVALIDATION))
        self.assertEqual(len(README_PROSE_BAN), 74)

    def test_claims(self):
        for phrase in ABNVALIDATION:
            with self.subTest(phrase=phrase):
                self.assertTrue(claims(phrase)[0])
        for phrase in NOABNVALIDATION:
            with self.subTest(phrase=phrase):
                self.assertEqual(claims(phrase), (False, True))
        self.assertEqual(claims(prose('```\nvalidate abn\n```')), (False, False))
        self.assertTrue(claims(prose('`validate abn`'))[0])
        self.assertEqual(claims('documented abn validation claim false'), (True, False))
        self.assertEqual(claims('abn validation claim audit'), (True, False))
        self.assertEqual(claims('documented no abn validation claim false'), (False, True))

    def test_stdnum(self):
        for source in ('from stdnum.au.abn import validate\nvalidate(x)', 'from stdnum.au.abn import validate as v\nv(x)', 'from stdnum.au.abn import is_valid\nis_valid(x)', 'from stdnum.au.abn import is_valid as iv\niv(x)', 'import stdnum.au.abn as ab\nab.validate(x)', 'import stdnum.au.abn as ab\nab.is_valid(x)', 'import stdnum.au.abn\nstdnum.au.abn.validate(x)', 'import stdnum.au.abn\nstdnum.au.abn.is_valid(x)', 'from stdnum.au import abn\nabn.validate(x)', 'from stdnum.au import abn\nabn.is_valid(x)', 'import stdnum.au\nstdnum.au.abn.validate(x)', 'import stdnum.au\nstdnum.au.abn.is_valid(x)', 'import stdnum.au as au\nau.abn.validate(x)', 'import stdnum.au as au\nau.abn.is_valid(x)', 'import stdnum\nstdnum.au.abn.validate(x)', 'import stdnum\nstdnum.au.abn.is_valid(x)', 'from stdnum.au.abn import validate\nx = validate(x)', 'from stdnum.au import abn\nresult = abn.is_valid(x)'):
            with self.subTest(source=source): self.assertTrue(evidence(source))
        for source in ('validate(x)', 'is_valid(x)', 'x.validate(x)', 'obj.is_valid(x)', 'from stdnum.au.abn import validate\ndef validate(x): pass\nvalidate(x)', 'from stdnum.au.abn import validate\nclass validate: pass\nvalidate(x)', 'from stdnum.au.abn import validate\nvalidate = x\nvalidate(v)', 'from stdnum.au.abn import validate\nvalidate: str = x\nvalidate(v)', 'from stdnum.au.abn import validate\nwith x as validate: pass\nvalidate(v)', 'from stdnum.au.abn import validate\nasync with x as validate: pass\nvalidate(v)', 'from stdnum.au import abn\nabn = 2\nabn.validate(x)', 'from stdnum.au import abn\ndef abn(): pass\nabn.validate(x)', 'from stdnum.au import abn\nwith x as abn: pass\nabn.validate(x)', 'from stdnum.au import abn\nasync with x as abn: pass\nabn.validate(x)', 'from stdnum.au.abn import *\nvalidate(x)', 'from stdnum.au.abn import validate', 'import stdnum.au.abn', 'from stdnum.au.abn import validate\nvalidate', 'import stdnum\nstdnum.abn.validate(x)', 'import stdnum.abn\nstdnum.abn.validate(x)', 'from stdnum import abn\nabn.validate(x)', 'from stdnum.au import vat\nvat.validate(x)'):
            with self.subTest(source=source): self.assertFalse(evidence(source))
        try:
            from stdnum.au import abn, acn, tfn
            from stdnum.exceptions import InvalidChecksum, InvalidLength, InvalidFormat, InvalidComponent, ValidationError
        except ImportError:
            return
        for value in ('51824753556', '83914571673', '83 914 571 673', '51 824 753 556', '51 824  753 556', '  51 824 753 556  ', '51824753556\n', '51824753556\r', '51824753556\t', '51 824 753 556', '51 824 753 556'):
            self.assertIs(abn.is_valid(value), True)
        for value in ('51824753557', '99 999 999 999', '5182475355', '518247535567', '518247535', '00000000000', '00000000001', '10000000000', '11111111111', '22222222222', '99999999999', '51/824/753/556', '518\t24753556', '5182475355 ', '', None, 51824753556, b'51824753556'):
            self.assertIs(abn.is_valid(value), False)
        for value, expected in [('51824753556','51824753556'), ('83 914 571 673','83914571673'), ('51 824 753 556','51824753556'), ('51 824  753 556','51824753556'), ('  51 824 753 556  ','51824753556'), ('51824753556\n','51824753556'), ('51824753556\r','51824753556'), ('51824753556\t','51824753556'), ('51 824 753 556','51824753556'), ('51 824 753 556','51824753556'), (' 51824753556','51824753556'), ('51824753556 ','51824753556')]:
            self.assertEqual(abn.validate(value), expected)
        for error, values in [(InvalidChecksum, ('51824753557','99 999 999 999','00000000001','10000000000','22222222222')), (InvalidLength, ('5182475355','518247535567','518247535','5182475355 ')), (InvalidFormat, ('','5182475355a','51-824-753-556','51.824.753.556','51824753556.','51/824/753/556','518\t24753556'))]:
            for value in values:
                with self.assertRaises(error): abn.validate(value)
        self.assertTrue(hasattr(abn, 'calc_check_digits'))
        for value, expected in [('824753556','51'),('914571673','83'),('518247535','94'),('51824753556','94'),('111111111','89'),('999999999','98'),('000000000','99'),('82475355','76'),('8247535567','51'),('518','23'),('','99')]: self.assertEqual(abn.calc_check_digits(value), expected)
        for value, expected in [('51 824 753 556','51824753556'), ('51-824-753-556','51-824-753-556')]: self.assertEqual(abn.compact(value), expected)
        for value, expected in [('51824753556','51 824 753 556'), ('5182475355','51 824 753 55')]: self.assertEqual(abn.format(value), expected)
        self.assertTrue(issubclass(InvalidFormat, ValidationError))
        self.assertTrue(issubclass(InvalidLength, InvalidFormat))
        self.assertTrue(issubclass(InvalidChecksum, ValidationError))
        self.assertTrue(issubclass(InvalidComponent, ValidationError))
        self.assertTrue(hasattr(abn, 'InvalidComponent'))
        for value in ('51824753557', '5182475355', '5182475355a'):
            with self.assertRaises(ValidationError) as caught:
                abn.validate(value)
            self.assertNotIsInstance(caught.exception, InvalidComponent)
        for value, expected in [('004 085 616', '004085616'), ('004085616', '004085616')]:
            self.assertEqual(acn.validate(value), expected)
            self.assertIs(acn.is_valid(value), True)
        for error, values in [(InvalidChecksum, ('004085617', '123456789')), (InvalidLength, ('00408561',))]:
            for value in values:
                with self.assertRaises(error): acn.validate(value)
        self.assertIs(acn.is_valid('004085617'), False)
        self.assertEqual(acn.validate('000000000'), '000000000')
        self.assertIs(acn.is_valid('000000000'), True)
        self.assertFalse(hasattr(acn, 'calc_check_digits'))
        self.assertEqual(acn.calc_check_digit('00408561'), '6')
        for value, expected in [('004085616', '53004085616'), ('004085617', '34004085617')]:
            self.assertEqual(acn.to_abn(value), expected)
        self.assertEqual(acn.compact('004 085 616'), '004085616')
        self.assertEqual(acn.format('004085616'), '004 085 616')
        for value, expected in [('123456782', '123456782'), ('123 456 782', '123456782')]:
            self.assertEqual(tfn.validate(value), expected)
            self.assertIs(tfn.is_valid(value), True)
        for value in ('123456789', '123456783', '12345678', '111111111'):
            with self.assertRaises(InvalidChecksum): tfn.validate(value)
            self.assertIs(tfn.is_valid(value), False)
        self.assertEqual(tfn.validate('000000000'), '000000000')
        self.assertIs(tfn.is_valid('000000000'), True)
        self.assertEqual(tfn.compact('123 456 782'), '123456782')
        self.assertEqual(tfn.format('123456782'), '123 456 782')

    def test_generic(self):
        for name in GENERIC_NAMES:
            with self.subTest(name=name):
                self.assertTrue(evidence('obj.' + name + '(x)'))
                self.assertTrue(evidence('from module import ' + name + ' as v\nv(x)'))
        for name in ('abn', 'is_valid', 'validate', 'compact', 'format', 'calc_check_digits'):
            self.assertFalse(evidence('obj.' + name + '(x)'))
        for source in ('x = thing()\nx.validate_abn(v)', 'from module import validate_abn\nvalidate_abn(v)', 'from module import validate_abn as v\nv(x)', 'obj.validate_abn(x)'):
            with self.subTest(source=source): self.assertTrue(evidence(source))
        for module, name in [('validators','abn'), ('idutils','is_abn')]:
            try: imported = __import__(module)
            except ImportError: continue
            self.assertFalse(hasattr(imported, name))

    def test_not_evidence(self):
        cases = ['import stdnum.au.abn as a\na.' + n + '(x)' for n in ('compact','clean','format','calc_check_digits')]
        cases += ['import stdnum.au.' + module + ' as a\na.' + name + '(x)' for module, names in [('acn',('validate','is_valid','calc_check_digit','to_abn')),('tfn',('validate','is_valid')),('luhn',('validate',)),('isin',('validate','is_valid','from_natid')),('pesel',('validate',)),('siren',('validate',)),('bsn',('validate',)),('dni',('validate',)),('isni',('validate',))] for name in names]
        cases += ['import idutils\nidutils.' + n + '(x)' for n in ('is_pmid','is_gnd','is_handle','is_rfc3987_iri','is_email','is_url','is_urn','is_lsid','is_viaf','is_isbn','is_isbn10','is_rfc3987_ipath_absolute','is_ean','is_ean13','is_ean8','is_issn')]
        cases += ['import idutils\nidutils.detect_identifier_schemes(x)', 'import validators\nvalidators.isin(x)', 'import re\nre.match(x, y)', 'import re\nre.search(x, y)', 'import re\nre.fullmatch(x, y)', 'len(x) == 11', 'x.isdigit()', 'lookup(x)', 'generate(x)', 'def validate_abn(x):\n    pass\nvalidate_abn(x)', '"validate abn"', '# validate_abn(x)', 'import subprocess\nsubprocess.run(["checker"])', 'if : broken']
        for source in cases:
            with self.subTest(source=source): self.assertFalse(evidence(source))
        self.assertFalse(evidence('from stdnum.au import abn'))
        self.assertFalse(evidence('abn.validate(x)'))
        try:
            import idutils
        except ImportError:
            return
        for name in ('is_viaf', 'is_isbn', 'is_isbn10', 'is_rfc3987_ipath_absolute', 'is_ean', 'is_ean13', 'is_ean8', 'is_issn'):
            self.assertIs(getattr(idutils, name)('51824753556'), False)
        self.assertIsNotNone(idutils.is_pmid('51824753556'))
        self.assertEqual(idutils.is_pmid('51824753556').span(), (0, 11))
        self.assertIsNone(idutils.is_gnd('51824753556'))
        self.assertEqual(idutils.detect_identifier_schemes('51824753556'), ['pmid'])
        self.assertEqual(idutils.detect_identifier_schemes('51 824 753 556'), [])

    def test_cli(self):
        out = io.StringIO()
        with self.assertRaises(SystemExit) as result, contextlib.redirect_stdout(out): main(['--version'])
        self.assertEqual(result.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), '0.1.0')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root/'docs').mkdir(); (root/'docs'/'x.md').write_text('validate abn')
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(['audit',directory,'--json']), 2)
                self.assertEqual(len(json.loads(out.getvalue())['findings']), 1)
            self.assertEqual(audit(directory)['findings'][0]['severity'], 'HIGH')
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(['audit',directory,'--verbose']), 2)
                self.assertIn('Documents: ', out.getvalue())
            with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(main(['audit',directory,'--ignore','docs','--ignore','other']), 0)
            (root/'tests').mkdir(); (root/'tests'/'test_example.py').write_text('from stdnum.au.abn import validate\nvalidate(x)')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['audit',directory]), 0)
                self.assertEqual(main(['audit',directory,'--fail-on','medium']), 2)
            self.assertEqual(audit(directory)['findings'][0]['severity'], 'MEDIUM')
            with contextlib.redirect_stderr(io.StringIO()): self.assertEqual(main(['audit',str(root/'missing')]), 1)
        root = Path(__file__).resolve().parents[1]
        self.assertFalse(audit(root)['findings'])
        text = (root/'README.md').read_text()
        self.assertEqual(claims(prose(text)), (False, False))
        for identifier in ('abn-validation-claim-audit','documented-abn-validation-claim-false','documented-no-abn-validation-claim-false'):
            self.assertNotIn(identifier, prose(text))
        self.assertNotIn('the phrase', text.lower())
        self.assertNotIn('a tool that', text.lower())
        for phrase in README_PROSE_BAN:
            with self.subTest(phrase=phrase):
                self.assertIsNone(re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', prose(text).lower()))
