import unittest
from convert_batch import select, output_name

def skin(name, **kw):
    return dict(manifest=name, kind='soloSkin', character=2, target_platform=19, target='Windows x64', all_references_resolved=True, objects={'Mesh':1}, **{}) | kw

class BatchTests(unittest.TestCase):
    def test_multiple_variants(self):
        r={'records':[skin('a.custom.json'),skin('nested/b.custom.json')]}
        self.assertEqual(len(select(r)),2)
        self.assertEqual(select(r,'nested/b.custom.json')[0]['manifest'],'nested/b.custom.json')
    def test_full_character_rejected(self):
        with self.assertRaisesRegex(ValueError,'full custom characters'):
            select({'records':[{'manifest':'c.custom.json','kind':'full-character'}]})
    def test_unresolved_rejected(self):
        with self.assertRaisesRegex(ValueError,'Unresolved'):
            select({'records':[skin('a.custom.json',all_references_resolved=False)]})
    def test_embedded_media_rejected(self):
        with self.assertRaisesRegex(ValueError,'visual assets'):
            select({'records':[skin('a.custom.json',objects={'AudioClip':1})]})
    def test_target_rejected(self):
        with self.assertRaisesRegex(ValueError,'Unsupported bundle target'):
            select({'records':[skin('a.custom.json',target_platform=13)]})
    def test_unknown_manifest(self):
        with self.assertRaisesRegex(ValueError,'Unknown manifest'):
            select({'records':[skin('a.custom.json')]},'bad.custom.json')
    def test_output_names_safe_and_unique(self):
        r=skin('nested/test skin.custom.json')
        self.assertEqual(output_name(r,1),'01-test-skin-iOS.zip')
        self.assertNotEqual(output_name(r,1),output_name(r,2))
if __name__=='__main__': unittest.main()
