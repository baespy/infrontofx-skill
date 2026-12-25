"""Where the things this skill does not ship live. Nothing here guesses a folder on your machine.

PED_REF_M / PED_REF_F  folders with your own extracts of the freemode ped: mp_m_freemode_01.yft.xml (mp_f_... for female)
                       and, for renders, the *.ydd.xml body parts (GtaAssets.exe extract, or CodeWalker)
BLENDER                the Blender executable (or `blender` on PATH)
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get('BLENDER') or shutil.which('blender') or 'blender'
REF_M = os.environ.get('PED_REF_M', '')
REF_F = os.environ.get('PED_REF_F', '')
SKEL_M = os.path.join(REF_M, 'mp_m_freemode_01.yft.xml') if REF_M else ''
PARTS = ('head_000_r', 'uppr_000_r', 'jbib_000_u', 'lowr_000_r', 'feet_000_u', 'hand_000_u')


def need_skel(path=SKEL_M):
    """The skeleton path, or a clear exit when it was not set."""
    if not path or not os.path.isfile(path):
        raise SystemExit('ped skeleton not found (%s): set PED_REF_M to the folder with mp_m_freemode_01.yft.xml, or pass --skel' % (path or 'PED_REF_M is empty'))
    return path
