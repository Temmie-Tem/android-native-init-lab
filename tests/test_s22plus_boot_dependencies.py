from pathlib import Path
import hashlib
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'workspace/public/src'))
from mainline.s22plus_root_handoff_h0.apt_inspect import dependencies as dep
from unittest.mock import patch


class DependencyTest(unittest.TestCase):
    before = b'TARGETS = a b\nINTERACTIVE = a\na: b\n'.ljust(780, b' ') + b'\n'

    def classify(self, data):
        with patch.object(dep, 'REFERENCE_HASH', hashlib.sha256(self.before).hexdigest()):
            return dep.compare(self.before, data)

    def test_order_and_membership_are_separate_from_edges(self):
        self.assertEqual(self.classify(b'INTERACTIVE=a\na: b\nTARGETS=b a')['classification'], 'ordering-changed-same-graph')
        self.assertEqual(self.classify(b'TARGETS=a b\nINTERACTIVE=b\na:b')['classification'], 'target-or-interactive-membership-changed')
        self.assertEqual(self.classify(b'TARGETS=a b\nINTERACTIVE=a\na:b\nb:')['classification'], 'rule-targets-changed')
        self.assertEqual(self.classify(b'TARGETS=a b\nINTERACTIVE=a\nb:a')['dependencies'],
                         {'removed':[('a','b')], 'added':[('b','a')]})

    def test_partial_or_ambiguous_syntax_never_implies_graph_equality(self):
        for extra in (b'INTERACTIVE=a', b'b: a a', b'include x', b'a: b', b'b: $(x)', b'b: \xff', b'\x00'):
            self.assertEqual(self.classify(self.before+extra)['classification'], 'unsupported-syntax')

    def test_byte_extraction_and_framing(self):
        h=hashlib.sha256(self.before).hexdigest()
        text='STATE=clean\nSUPER='+('a'*64)+'\nFILE=781 '+h+'\nHEX='+self.before.hex()+'\nREAD_COMPLETE\nBOUND_END\n'
        with patch.object(dep, 'REFERENCE_HASH', h):
            report,data=dep.decode(text,self.before)
            self.assertEqual((data,report['comparison']['classification']),(self.before,'byte-identical'))
            for bad in (text.replace('FILE=781','FILE=780'),text.replace(h,'b'*64),text[:-5],text+'HEX=aa\n'):
                with self.assertRaises(ValueError):
                    dep.decode(bad,self.before)
