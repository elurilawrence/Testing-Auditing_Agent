import importlib.util,io,os,sys,tempfile,unittest,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('setup_tools_test',ROOT/'setup_tools.py')
setup=importlib.util.module_from_spec(spec);spec.loader.exec_module(setup)

class SetupTests(unittest.TestCase):
    def test_normal_extraction_with_strip(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=root/'asset.zip'
            with zipfile.ZipFile(archive,'w') as z:z.writestr('root/bin/tool.exe',b'fixture')
            setup.extract(archive,root/'out',strip=1)
            self.assertEqual((root/'out/bin/tool.exe').read_bytes(),b'fixture')
    def test_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=root/'asset.zip'
            with zipfile.ZipFile(archive,'w') as z:z.writestr('../outside.txt',b'unsafe')
            with self.assertRaises(ValueError):setup.extract(archive,root/'out')
            self.assertFalse((root/'outside.txt').exists())
    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=root/'asset.zip';entry=zipfile.ZipInfo('link');entry.create_system=3;entry.external_attr=(0o120777<<16)
            with zipfile.ZipFile(archive,'w') as z:z.writestr(entry,b'/private')
            with self.assertRaises(ValueError):setup.extract(archive,root/'out')
    def test_hash_helper(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'bytes';p.write_bytes(b'abc')
            self.assertEqual(setup.digest(p),'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
    def test_pinned_release_selection(self):
        url=setup.release_asset('gitleaks-release.json',lambda n:n.endswith('windows_x64.zip'))
        self.assertIn('gitleaks_8.30.1_windows_x64.zip',url)

if __name__=='__main__':unittest.main()
