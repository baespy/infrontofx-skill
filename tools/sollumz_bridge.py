"""Finds Sollumz however it is installed, and reads and writes game files with or without PyMateria."""
import importlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CW = os.path.join(HERE, '..', 'prop-forge', 'pipeline', 'scripts', 'cw.ps1')


class SollumzBridge:
    package = ''

    @classmethod
    def names(cls):
        import addon_utils
        found = [m.__name__ for m in addon_utils.modules(refresh=False) if m.__name__.split('.')[-1].lower() == 'sollumz']
        return found or ['Sollumz', 'bl_ext.user_default.sollumz', 'bl_ext.blender_org.sollumz']

    @classmethod
    def enable(cls):
        if cls.package:
            return cls.package
        import addon_utils
        for name in cls.names():
            if addon_utils.enable(name, default_set=True, persistent=True):
                cls.package = name
                break
        else:
            raise SystemExit('Sollumz is not installed in this Blender: node scripts/pipeline.mjs doctor')
        if not importlib.import_module(cls.package + '.dependencies').IS_SZIO_AVAILABLE:
            raise SystemExit('Sollumz lacks its szio package: open Blender once, Preferences > Add-ons > Sollumz > Install Dependencies')
        cls.safe_cache()
        if cls.package != 'Sollumz':
            for name, module in list(sys.modules.items()):
                if name == cls.package or name.startswith(cls.package + '.'):
                    sys.modules['Sollumz' + name[len(cls.package):]] = module
        return cls.package

    @staticmethod
    def safe_cache():
        """szio keeps one name cache for all Blender runs and writes it in place: a run that reads it at that moment
        stops with EOFError, and a broken file stops every later run. Read it forgivingly, replace it in one step."""
        resolver = importlib.import_module('szio.jenkhash').HashResolver
        read, write = resolver.load_cache, resolver.save_cache

        def load_cache(self, path):
            try:
                read(self, path)
            except Exception:
                self._cache = {}

        def save_cache(self, path):
            part = '%s.%d' % (path, os.getpid())
            try:
                write(self, part)
                os.replace(part, path)
            except OSError:
                if os.path.exists(part):
                    os.remove(part)

        resolver.load_cache, resolver.save_cache = load_cache, save_cache

    @classmethod
    def native(cls):
        cls.enable()
        return bool(importlib.import_module(cls.package + '.dependencies').IS_SZIO_NATIVE_AVAILABLE)

    @staticmethod
    def engine(scene, samples=12):
        """Eevee, or Cycles on the processor when INFRONTOFX_CPU is set (no graphics card)"""
        if os.environ.get('INFRONTOFX_CPU'):
            scene.render.engine = 'CYCLES'
            scene.cycles.samples = samples
            scene.cycles.use_denoising = True
            return
        for name in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
            try:
                scene.render.engine = name
                return
            except TypeError:
                continue

    @staticmethod
    def codewalker(mode, source, target):
        shell = shutil.which('powershell') or shutil.which('pwsh')
        if not shell:
            raise SystemExit('PyMateria is missing and PowerShell was not found, so no game file can be written')
        run = subprocess.run([shell, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', CW, mode, source, target], capture_output=True, text=True, errors='replace', timeout=180)
        if run.returncode:
            raise SystemExit('CodeWalker %s failed for %s: %s' % (mode, source, (run.stdout + run.stderr)[-600:]))

    @classmethod
    def formats(cls, stream, xml):
        return (('NATIVE', stream), ('CWXML', xml)) if cls.native() else (('CWXML', xml),)

    @classmethod
    def finish(cls, name, extension, stream, xml):
        if not cls.native():
            cls.codewalker('frombin', os.path.join(xml, name + extension + '.xml'), os.path.join(stream, name + extension))
            print('EXPORT_NATIVE through CodeWalker', name + extension)

    @classmethod
    def readable(cls, folder, filename):
        if cls.native():
            return folder, filename
        target = tempfile.mkdtemp(prefix='sollumz-read-')
        cls.codewalker('toxml', os.path.join(folder, filename), target)
        stem = os.path.splitext(filename)[0]
        textures = os.path.join(target, stem)
        if os.path.isdir(os.path.join(folder, stem)):
            shutil.copytree(os.path.join(folder, stem), textures, dirs_exist_ok=True)
        os.makedirs(textures, exist_ok=True)
        for item in [name for name in os.listdir(target) if name.lower().endswith('.dds')]:
            shutil.move(os.path.join(target, item), os.path.join(textures, item))
        return target, filename + '.xml'

    @classmethod
    def load(cls, folder, filename):
        import bpy
        source, item = cls.readable(folder, filename)
        reader = bpy.ops.sollumz.import_ytyp_io if '.ytyp' in item else bpy.ops.sollumz.import_assets
        return reader(directory=source.rstrip('/\\') + os.sep, files=[{'name': item}])

    @classmethod
    def save(cls, name, extension, stream, xml, **options):
        import bpy
        writer = bpy.ops.sollumz.export_ytyp_io if extension == '.ytyp' else bpy.ops.sollumz.export_assets
        for kind, folder in cls.formats(stream, xml):
            os.makedirs(folder, exist_ok=True)
            print('EXPORT', kind, name + extension, writer(directory=folder.rstrip('/\\') + os.sep, use_custom_settings=True, target_formats={kind}, target_versions={'GEN8'}, **options))
        cls.finish(name, extension, stream, xml)
