"""Voxbotz factory programs: the source of truth. Writes src/vb_bank.h.

    python tools/bank.py            write the header (uses tools/bank_levels.json when it is there)
    python tools/bank.py --level    read build/levels.txt (written by the probe) and store a Volume for every program
                                    so they all play at about the same loudness, then write the header

A program is a name plus the parameters that differ from the defaults (ids from tools/panel.py; a choice may be given
by its name). say="Hello I Am" fills the eight words. Names are plain words, never brands or artists.
"""
import json, sys, pathlib
import panel

root = pathlib.Path(__file__).resolve().parents[1]
TARGET_DB = -19.0       # RMS of the probe's phrase over the moments when it sounds
PEAK_MAX = 0.62         # ... but never a peak above this


def prog(name, say=None, **kw):
    v = {}
    if say is not None:
        w = say.split()
        assert len(w) <= 8 and all(x in panel.WORDS for x in w), (name, [x for x in w if x not in panel.WORDS])
        for i in range(8):
            kw["w%d" % (i + 1)] = w[i] if i < len(w) else "-"
    for k, x in kw.items():
        assert k in panel.ID, (name, k)
        p = panel.params[panel.ID[k]]
        if isinstance(x, str):
            assert p[6] == "choice" and x in p[7], (name, k, x)
            x = p[7].index(x)
        v[k] = x
    return name, v


P = prog
DRY = dict(rmix=0, ens="Off")
ROOM = dict(rmix=20, rsize=45, rdamp=50)
HALL = dict(rmix=38, rsize=80, rdamp=35)
SLOW = dict(atk=500, rel=1500, catk=900, crel=2500)
NOVOC = dict(vocode=0)
CHOIR = dict(vocode=0, choir=85)
TALK = dict(vocode=0, talkbox=85)
COMP = dict(vocode=0, compute=85)
BENT = dict(bent="Bent")
MONO = dict(kmode="Mono", glide=70)

PROGRAMS = [
    # Every program must differ from its neighbours in something you hear at once: who speaks, what sings, how many bands,
    # which robot, how it is chopped. tools/tone_check.py measures it.
    # ---- 1-14: the robot talks, one word a key ----
    P("Hello Robot", "Hello I Am Your Robot", o1wave="Saw", fat=35, rmix=12),
    P("We Are Electric", "We Are Electric Robot People", bands="16", ens="Trio + Ch", ensdepth=70, chord="Fifths", rmix=18),
    P("Dance Machine", "Dance Machine Dance Machine Work It", bands="12", o1wave="Pulse", o1shape=30, o2lev=0, sub=45, diction=65, **DRY),
    P("One Two Three Four", "One Two Three Four", o1wave="Buzz", o2lev=20, bands="24", diction=75, rmix=6),
    P("Human Heart", "My Heart Is Human", ens="Triple", ensdepth=70, atk=30, rel=600, chord="Min 9", strum=40, **HALL),
    P("Tiny Robot", "Hey You Come Play With Me", shift=6, octave=1, o1wave="Pulse", o1shape=60, sub=0, width=40, rmix=10),
    P("Giant Robot", "I Am The Future", shift=-6, octave=-1, sub=60, o1wave="Saw", fat=50, slur=45, drive=30, tilt=20, rmix=22),
    P("Loop The Party", "Party People Get On Up", trig="Loop", speed=125, bands="16", chord="Min 7", voicing="Open", ens="Chorus", dmix=14, dtime="1/8 D"),
    P("Space Planet", "Space Planet World", speed=60, pmix=65, prate=0.12, pfb=55, atk=60, rel=1800, dmix=26, dtime="1/4 D", dfb=50, **HALL),
    P("Slow Night Drive", "Night Time Electric World", speed=70, o2semi=-12, o2lev=70, ens="Triple", ensdepth=80, tilt=-30, rmix=28, rsize=65, low=2),
    P("Yes No Maybe Baby", "Yes No Yes No Baby", bands="8", o1wave="Triangle", o1shape=80, width=70, ens="Chorus", rmix=8),
    P("Monotone Danger", "Danger Danger Danger Human", inflect=0, kmode="Mono", o1wave="Pulse", o1shape=10, o2lev=0, sub=0, noise=0, fat=0, bands="12", diction=80, **DRY),
    P("Whisper To Me", "I Want To Hear You", noise=95, o1lev=0, o2lev=0, sub=0, fat=0, hiss=70, width=35, **HALL),
    P("Funky Greasy Soul", "Funky Greasy Soul Music", chord="Dom 9", o1wave="Organ", o2lev=30, o2wave="Organ", o2semi=12, slur=30, drive=35, ens="Duo", rmix=12),

    # ---- 15-24: your own voice (or any track) opens the synth; without a track they say their words ----
    P("Your Voice Here", "Hey This Is Your Voice", bands="24", fat=30, even=55, rmix=14),
    P("Velvet Backing Choir", "I Feel Love", bands="16", chord="Maj 9", voicing="Open", choir=35, vowel=45, ens="Triple", ensdepth=80, atk=40, rel=900, **HALL),
    P("Ten Band Classic", "We Are Robot", bands="12", width=62, o1wave="Saw", o2lev=40, ens="Triple", ensdepth=60, cthru=12, hiss=35, rmix=10),
    P("Follow My Tune", "Sing It With Me Baby", follow=100, snap="Minor", skey="A", ckey="A min", bands="24", fat=45, dmix=16, rmix=20),
    P("Hard Tune Robot", "I Love You Baby", follow=100, snap="Pentatonic", skey="C", o1wave="Buzz", o2lev=0, diction=60, glide=0, ens="Duo", rmix=16),
    P("Accent Dive", "Work It Work It Out", accent=-70, bands="16", o1wave="Pulse", o1shape=70, drive=30, rmix=10),
    P("Frozen Vowel Pad", "We", freeze="Off", fall=4000, rise=250, bands="24", ens="Trio + Ch", ensdepth=85, slur=80, pmix=45, prate=0.15, **SLOW, **HALL),
    P("Stutter Gate", "All Night All Day", stutter="1/16", bands="16", trig="Loop", o1wave="Saw", fat=60, dmix=18, dtime="1/8 D"),
    P("Voice Opens Track", "Hear The Music", csrc="Both", cgain=6, o1lev=40, o2lev=25, bands="24", even=60, width=58, rmix=6),
    P("Drums Open Synth", "Drum And Bass", source="Beat", beat="Electro", bdecay=140, bands="8", kmode="Drone", chord="Min 7", o1wave="Saw", fat=60, ens="Duo", rmix=12),

    # ---- 25-34: the choir (no words at all) ----
    P("Human Voices", choir=85, vocode=0, vowel=50, ens="Triple", ensdepth=70, **HALL),
    P("Oo Choir Low", choir=85, vocode=0, vowel=6, octave=-1, csize=-35, ens="Triple", ensdepth=60, rmix=40, rsize=85, rdamp=60, catk=300, crel=1500),
    P("Children Of Tin", choir=85, vocode=0, vowel=78, csize=55, octave=1, ens="Chorus", vib=35, catk=40, crel=500, rmix=28, rsize=60),
    P("Breath Choir", choir=80, vocode=0, vowel=38, noise=55, o1lev=45, o2lev=30, sub=0, catk=600, crel=2500, ens="Trio + Ch", **HALL),
    P("Ah To Ee Machine", "I Am You", choir=70, vocode=45, vowel=62, mdepth=25, mrate=0.15, mshape="Drift", ens="Triple", chord="Sus 13", strum=120, **HALL),
    P("Cathedral Of Rust", choir=90, vocode=0, vowel=30, reso=40, stretch=18, o2semi=-12, o2lev=70, catk=1800, crel=5000, ens="Trio + Ch", rmix=60, rsize=100, rdamp=25),
    P("Choir Stabs", choir=90, vocode=0, vowel=55, catk=5, crel=140, chord="Min 11", ens="Duo", dmix=22, dtime="1/8 D", drive=25, rmix=14),
    P("One Finger Gospel", choir=80, vocode=0, vowel=42, chord="Key 9th", ckey="Db maj", voicing="Drop 2", strum=60, vib=25, ens="Triple", catk=120, crel=900, sub=45, **HALL),
    P("Glass Throats", choir=85, vocode=0, vowel=95, o1wave="Triangle", o1shape=90, o2semi=19, o2lev=50, sub=0, width=30, ens="Chorus", pmix=40, catk=250, crel=2800, **HALL),
    P("Haunted Radio Choir", choir=80, vocode=0, vowel=22, fmix=35, fhz=7, ffb=40, tilt=-25, wide=60, low=-6, high=-4, rmix=45, rsize=70, catk=700, crel=2200),

    # ---- 35-44: the talk box ----
    P("Tube Talker", "Hey Baby I Feel Good", o1wave="Saw", tbite=65, tdrive=50, ens="Off", rmix=10, slur=35, **TALK, **MONO),
    P("Wah Wah Words", "Yeah Yeah You Know", tmouth=150, tbite=75, o1wave="Pulse", tdrive=60, slur=60, ens="Off", dmix=14, **TALK, **MONO),
    P("Talking Clav", "Get Up Get Down", o1wave="Pulse", o1shape=5, o2lev=0, sub=0, atk=1, rel=90, tbite=60, tdrive=20, ens="Duo", **TALK),
    P("Soft Mouth Lead", "You And I", o1wave="Triangle", o2wave="Triangle", tbite=40, tdrive=10, tubes=70, vib=30, slur=70, dmix=24, dtime="1/4", ens="Chorus", kmode="Mono", glide=120, vocode=0, talkbox=85, **HALL),
    P("Talk Bass", "Work Work Work It", octave=-2, o1wave="Saw", sub=70, tbite=50, tdrive=70, tubes=20, ens="Off", rmix=0, **TALK, **MONO),
    P("Chord Talker", "Feel The Rhythm", chord="Min 9", voicing="Open", tbite=45, tdrive=25, ens="Triple", rmix=22, **TALK),
    P("Duck Machine", "Hey Hey Hey", shift=5, tbite=95, tmouth=180, o1wave="Buzz", tdrive=40, ens="Off", rmix=6, **TALK),
    P("Tape Mouth Take", "Turn The Bass Up", talkbox=70, vocode=35, o1wave="Saw", tdrive=80, drive=45, high=-5, ens="Duo", rmix=8, **MONO),
    P("Free Running Mouth", "I You We They Me It", trig="Free Run", speed=45, slur=90, tmouth=130, talkbox=85, vocode=0, kmode="Drone", chord="Fifths", pmix=50, rmix=30, dmix=18),
    P("Robot Trumpet", "To To To To", o1wave="Organ", o1shape=85, tbite=70, tdrive=55, vib=25, kmode="Mono", glide=30, talkbox=85, vocode=0, ens="Off", rmix=20),

    # ---- 45-54: the speech computer ----
    P("Spelling Toy", "One Two Three Four Yes No", crate=26, cbits=3, ccrush=35, cbuzz=35, o1wave="Buzz", o2lev=0, sub=0, fat=0, **COMP, **DRY),
    P("Two Bit Oracle", "The Future Is Not Human", crate=12, cbits=1, ccrush=55, cbuzz=60, o1wave="Pulse", o2lev=0, sub=20, ens="Off", dmix=20, **COMP),
    P("Arcade Announcer", "Danger Danger Get Out", crate=18, cbits=2, ccrush=70, cbuzz=50, octave=1, o1wave="Pulse", o1shape=40, sub=0, ens="Off", rmix=8, **COMP),
    P("Computer World Tour", "Computer Computer Hello World", compute=60, vocode=60, bands="16", crate=16, cbits=3, chord="Fifths", ens="Duo", rmix=14),
    P("Chip Choir", choir=45, vocode=0, compute=70, vowel=50, crate=9, cbits=2, ccrush=45, chord="Maj 7", trig="Free Run", kmode="Drone", ens="Chorus", rmix=22),
    P("Slow Dial Up", "Come On Computer", crate=5, cbits=4, ccrush=25, speed=55, reso=55, compute=85, vocode=0, dmix=28, dtime="1/16", dfb=60, ens="Off"),
    P("Bit Bass Words", "Bass Bass Bass Down", octave=-2, sub=80, crate=30, cbits=2, cbuzz=80, ccrush=30, compute=85, vocode=0, ens="Off", rmix=0),
    P("Broken Elevator", "Up Down Up Down Stop", compute=80, vocode=0, accent=60, inflect=100, crate=20, cbits=3, fmix=30, fhz=60, ens="Off", rmix=30, rsize=30),
    P("Robot Newsreader", "Good Day People This Is The World", trig="Sentence", compute=55, vocode=55, crate=40, cbits=5, ccrush=10, inflect=60, ens="Off", rmix=5),
    P("Quantum Lullaby", "Good Night Baby", compute=70, vocode=25, crate=8, cbits=4, o1wave="Triangle", chord="Maj 9", strum=140, octave=1, sub=0, ens="Trio + Ch", rmix=45, rsize=85),

    # ---- 55-66: rhythm, patch and shifter ----
    P("Kick Snare Mouth", source="Beat", beat="Boom Bap", bdecay=220, bands="12", chord="Min 7", o1wave="Buzz", kmode="Drone", rmix=10),
    P("Trap Hat Choir", choir=70, vocode=0, source="Beat", beat="Trap", bgate=95, bdecay=70, vowel=60, chord="Min 9", kmode="Drone", ens="Duo", rmix=18),
    P("Gated Talkers", "Move Your Body", trig="Loop", bgate=90, beat="Sixteens", bdecay=60, bands="16", fat=60, chord="Fifths", dmix=16),
    P("Upside Down Voice", "Turn The World Down", patch="Flip", bands="16", tilt=-20, ens="Duo", rmix=18),
    P("Comb Teeth", "Come And Play", patch="Comb", bands="24", width=20, reso=35, o1wave="Saw", fat=70, ens="Chorus", rmix=20),
    P("Scatter Brain", "My Mind Is Not My Mind", patch="Scatter", bands="24", mdepth=30, msync="1/8", mshape="Steps", ens="Duo", dmix=18),
    P("Bell Prophet", "I See The Future", fmix=80, fhz=137, ffb=45, reso=60, o1wave="Triangle", o1shape=80, octave=1, sub=0, atk=10, rel=2500, **HALL),
    P("Barber Pole Voice", "Up And Up And Up", fmix=60, fhz=3, ffb=80, fwide=100, trig="Loop", speed=60, ens="Off", bands="24", rmix=24),
    P("Ringing Bottles", "Make It Good", reso=95, width=15, bands="24", fall=900, o1wave="Buzz", noise=35, stretch=25, rmix=30, ens="Chorus"),
    P("Wide Load", "Power Power Give Me Power", octave=-1, bands="12", width=85, spread=100, sub=70, fat=80, drive=60, ens="Duo", rmix=8, low=3),
    P("Motion Sickness", "Turn Turn Turn", mdepth=80, msync="1/4", mshape="Triangle", bands="16", trig="Loop", speed=80, ens="Triple", pmix=40, rmix=16),
    P("Ring Of Robots", "All Robot All Robot", ring=85, o2semi=7, o2det=30, o1lev=30, o2lev=20, bands="16", chord="Octaves", ens="Off", dmix=22, dtime="1/8 T", rmix=14),

    # ---- 67-80: BENT ----
    P("Bent: Hot Crystal", "Hello Hello Hello", b_xtal=55, compute=60, vocode=50, **BENT, ens="Off", rmix=10),
    P("Bent: Wrong Address", "I Am Your Good Robot", b_rot=55, bands="16", **BENT, rmix=14),
    P("Bent: Babble", "Hello I Am Your Robot", b_rom="Babble", trig="Free Run", bands="16", fat=40, **BENT, dmix=18),
    P("Bent: Stuck Record", "Love Love You", b_rom="Loop", trig="Word", b_leak=15, bands="24", chord="Min 7", **BENT, rmix=20),
    P("Bent: Leaky Choir", choir=45, vocode=55, b_leak=75, b_cross=30, vowel=35, chord="Min 11", **BENT, **SLOW, **HALL),
    P("Bent: Howlaround", "Can You Hear Me", b_howl=70, bands="12", o1wave="Pulse", **BENT, dmix=20, rmix=18),
    P("Bent: Flat Battery", "Good Night", b_starve=85, b_xtal=25, speed=70, octave=-1, compute=55, vocode=55, **BENT, ens="Off", rmix=6),
    P("Bent: Wire Salad", "Feel The Electric World", b_cross=85, bands="24", fat=50, **BENT, ens="Duo", rmix=14),
    P("Bent: Possessed Toy", "Come Play With Me", b_xtal=70, b_rot=35, b_starve=40, shift=4, compute=85, vocode=0, crate=14, cbits=2, **BENT, ens="Off", rmix=34, rsize=60),
    P("Bent: Alien Choir", choir=85, vocode=0, b_cross=55, b_leak=40, vowel=80, fmix=45, fhz=23, ffb=50, patch="Halves", **BENT, **HALL),
    P("Bent: Drunk Talker", "I Feel Good", b_xtal=35, b_starve=55, talkbox=85, vocode=0, slur=90, speed=65, glide=250, kmode="Mono", **BENT, ens="Off", rmix=12),
    P("Bent: Rot Beat", "Dance Dance Dance", b_rot=80, b_rom="Loop", bgate=85, beat="Electro", trig="Free Run", kmode="Drone", chord="Fifths", **BENT, ens="Off", dmix=14),
    P("Bent: Feedback Pet", "Hey", b_howl=100, b_leak=30, bands="8", mdepth=20, mrate=0.3, o1wave="Triangle", **BENT, rmix=20),
    P("Bent: Total Failure", "Yes No Stop Start Up Down", b_cross=60, b_leak=35, b_howl=45, b_starve=60, b_xtal=45, b_rot=70, b_rom="Babble", trig="Free Run", compute=50, talkbox=40, vocode=50, **BENT, rmix=22),
]


def main():
    levels_file = root / "tools/bank_levels.json"
    levels = json.loads(levels_file.read_text()) if levels_file.exists() else {}
    if "--level" in sys.argv:
        import math
        for line in (root / "build/levels.txt").read_text().splitlines():
            parts = line.split("\t")
            if len(parts) < 4 or parts[0] != "LEVEL":
                continue
            name, rms, peak = parts[1], float(parts[2]), float(parts[3])
            now = levels.get(name, panel.params[0][2])
            step = min(TARGET_DB - rms, 20 * math.log10(PEAK_MAX / max(peak, 1e-6)))
            levels[name] = round(max(-30.0, min(3.0, now + step)), 1)
        levels_file.write_text(json.dumps(levels, indent=1) + "\n")
    names = [n for n, _ in PROGRAMS]
    assert len(set(names)) == len(names)
    out = ["// Written by tools/bank.py: do not edit.", "#pragma once", '#include "vb_params.h"', "namespace vb {",
           "struct BankValue { int id; float value; };", "struct BankProgram { const char* name; int count; BankValue values[56]; };",
           "static const BankProgram factoryBank[] = {"]
    for name, v in PROGRAMS:
        v = dict(v)
        if name in levels:
            v["volume"] = levels[name]
        for k, x in v.items():
            _, _, _, lo, hi, _, _, _, _ = panel.params[panel.ID[k]]
            assert lo <= x <= hi, (name, k, x)
        assert len(v) <= 56 and len(name) <= 24, name
        items = ", ".join("{k%s, %gf}" % (k, x) if isinstance(x, float) and x != int(x) else "{k%s, %d}" % (k, x)
                          for k, x in v.items())
        out.append('    {"%s", %d, {%s}},' % (name, len(v), items))
    out += ["};", "}"]
    (root / "src/vb_bank.h").write_text("\n".join(out) + "\n")
    print("bank: %d programs%s" % (len(PROGRAMS), "" if levels else " (not levelled yet)"))


if __name__ == "__main__":
    main()
