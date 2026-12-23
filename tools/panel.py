"""One ordered contract for Voxbotz: the parameter list (order and ids are permanent once released), which page and
Q-Link column each parameter is on, and src/vb_params.h for the engine. tools/make_skin.py imports it to draw the skin.

    python tools/panel.py        writes src/vb_params.h and refreshes plugin.json
"""
import json, pathlib

VERSION = "0.1.0"
UID = "Vxbz"
DESCRIPTION = ("A talking robot: a 24-band vocoder synth that needs no microphone. Build a sentence from ninety-seven words on "
               "eight knobs and every key you play speaks the next one; or put the insert Voxbotz Send on any track and "
               "that track becomes the voice, or the synth the voice opens. Four robots in parallel (vocoder, choir, talk box, "
               "speech computer), band patching, freeze and stutter in time, frequency shifter, pitch follow, takes you record "
               "from the live voice, one-key chords, ensemble, phaser, echo, reverb and a BENT page.")
root = pathlib.Path(__file__).resolve().parents[1]

SOURCE = ["Auto", "Words", "Live", "Take", "Beat"]
# The dictionary. src/vb_speech.h holds the phonemes of each word in the same order (a test compares the two lists).
WORDS = ["-", "I", "You", "We", "They", "Me", "It", "This", "The", "A", "My", "Your", "Our",
         "Am", "Are", "Is", "Can", "Will", "Do", "Go", "Want", "Need", "Feel", "Know", "Love", "Hate", "Move", "Dance", "Work", "Play",
         "Talk", "Sing", "Say", "Hear", "See", "Come", "Get", "Give", "Take", "Make", "Wake", "Run", "Stop", "Start", "Turn", "Break",
         "Robot", "Human", "Machine", "Computer", "Music", "Rhythm", "Bass", "Drum", "Body", "Voice", "Mind", "Heart", "Soul",
         "Night", "Day", "Time", "Future", "World", "Space", "Planet", "Money", "Power", "Party", "People", "Baby", "Danger",
         "Funky", "Electric", "Greasy", "Good", "Bad", "New", "All", "Up", "Down", "In", "On", "Out", "To", "For", "With", "And",
         "Not", "No", "Yes", "Yeah", "Hey", "Hello", "One", "Two", "Three", "Four"]
TRIG = ["Word", "Sentence", "Loop", "Free Run"]
OFFON = ["Off", "On"]
TAKES = ["Take 1", "Take 2", "Take 3", "Take 4"]
SNAP = ["Free", "Semitones", "Major", "Minor", "Pentatonic"]
ROOTS = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
STUT = ["Off", "1/2", "1/4", "1/8", "1/8 T", "1/16", "1/16 T", "1/32"]
CSRC = ["Keys", "Track", "Both"]
VOWELS = ["Oo", "Oh", "Ah", "Eh", "Ee"]
BEATS = ["Four Floor", "Backbeat", "Electro", "Boom Bap", "Half Time", "Trap", "Tresillo", "Sixteens"]
BANDS = ["8", "12", "16", "24"]
PATCH = ["Straight", "Flip", "Swap Pairs", "Halves", "Comb", "Scatter"]
SYNC = ["Free", "4 Bars", "2 Bars", "1 Bar", "1/2", "1/4", "1/8", "1/16"]
LSHAPES = ["Sine", "Triangle", "Saw", "Square", "Steps", "Drift"]
WAVES = ["Saw", "Pulse", "Triangle", "Buzz", "Organ"]
KEYS = ["Poly", "Mono", "Drone"]
ENS = ["Off", "Triple", "Duo", "Chorus", "Trio + Ch"]
DIVS = ["1/16", "1/8 T", "1/8", "1/8 D", "1/4", "1/4 D", "1/2"]
CHORDS = ["Off", "Octaves", "Fifths", "Major", "Minor", "Maj 7", "Min 7", "Dom 9", "Maj 9", "Min 9", "Min 11", "6 / 9", "Sus 13",
          "Key 7th", "Key 9th"]
CKEYS = [r + m for r in ROOTS for m in (" maj", " min")]
VOICINGS = ["Close", "Open", "Drop 2", "Wide"]
WHEEL = ["Vibrato", "Shift", "Stutter", "Shifter"]
ROM = ["Stock", "Loop", "Babble"]
BEND = ["Stock", "Bent"]

pages = {}      # page -> list of columns, each (caption, [parameter indices])
params = []     # (id, name, default, lo, hi, unit, kind, choices, decimals)


def page(label):
    global cols
    cols = pages.setdefault(label, [])


def col(caption):
    global slots
    slots = []
    cols.append((caption, slots))


def add(id, name, val, lo=0, hi=100, unit="%", kind="float", choices=None, dec=0):
    slots.append(len(params))
    params.append((id, name, val, lo, hi, unit, kind, choices, dec))


def choice(id, name, opts, index=0):
    add(id, name, index, 0, len(opts) - 1, "", "choice", opts)


def whole(id, name, val, lo, hi, unit=""):
    add(id, name, val, lo, hi, unit, "int")


def again(id):
    """The same parameter on a second page: the four things you reach for most are also on VOX."""
    slots.append(id)


# Parameter 0 is the master volume: the MPC nudges parameter 0 on every load. It is drawn on VOX (OUT, bottom).
page("VOX")
col("OUT")
add("volume", "Volume", -6, -40, 6, "dB", dec=1)
out = slots
col("TALK")
choice("source", "Source", SOURCE, 0)                # Auto: the live track while Voxbotz Send is running, else the words
add("speed", "Speed", 100, 10, 400, "%", "log")
add("shift", "Shift", 0, -12, 12, "st", dec=1)       # moves the formants, not the notes: giant ... mouse
add("hiss", "S Sounds", 50)
col("ROBOTS")
add("vocode", "Vocoder", 85)
add("choir", "Choir", 0)
add("talkbox", "Talk Box", 0)
add("compute", "Computer", 0)

page("SPEAK")
col("WORDS 1-4")
for n, w in enumerate(("Hello", "I", "Am", "Your"), 1):
    choice("w%d" % n, "Word %d" % n, WORDS, WORDS.index(w))
col("WORDS 5-8")
for n, w in enumerate(("Robot", "-", "-", "-"), 5):
    choice("w%d" % n, "Word %d" % n, WORDS, WORDS.index(w))
col("DELIVERY")
choice("trig", "Speak On", TRIG, 0)                  # each key the next word, or the sentence from its start, or round and round
add("slur", "Slur", 20)                              # how lazily the mouth moves from sound to sound
add("inflect", "Inflect", 25)                        # the sentence's own rise and fall bends the notes
add("diction", "Diction", 50)                        # sharp formants or mumble
col("TAKES")
choice("rec", "Record", OFFON, 0)                    # records the live voice into the chosen take (up to 8 seconds)
choice("take", "Take", TAKES, 0)
add("tstart", "Take Start", 0)
add("tlen", "Take Length", 100, 2, 100)

page("EARS")
col("LISTEN")
add("gain", "Mic Gain", 0, -24, 24, "dB", dec=1)
add("gate", "Gate", 15)
add("even", "Even Out", 40)                          # a leveller, so quiet words still open the bands
add("clarity", "Clarity", 50)
col("PITCH")
add("follow", "Follow", 0)                           # the synth sings the voice's own tune; no keys needed
choice("snap", "Snap", SNAP, 1)
choice("skey", "Snap Key", ROOTS, 0)
add("accent", "Accent Bend", 0, -100, 100)           # loud syllables bend the notes up (or down)
col("HOLD")
choice("freeze", "Freeze", OFFON, 0)
choice("stutter", "Stutter", STUT, 0)                # sample and hold of the whole mouth, in time
add("rise", "Rise", 2, 0.5, 500, "ms", "log", dec=1)
add("fall", "Fall", 18, 2, 5000, "ms", "log")
col("CARRIER")
choice("csrc", "Carrier", CSRC, 0)                   # what the voice opens: the keys, a track (Send To Synth), or both
add("cgain", "Track Gain", 0, -24, 24, "dB", dec=1)
add("cthru", "Synth Thru", 0)
add("vthru", "Voice Thru", 0)

page("ROBOTS")
col("CHOIR")
add("vowel", "Vowel", 50, unit="")
add("csize", "Choir Size", 0, -100, 100, "")         # giants ... children
add("catk", "Choir Attack", 60, 2, 8000, "ms", "log")
add("crel", "Choir Release", 500, 20, 12000, "ms", "log")
col("TALK BOX")
add("tbite", "Talk Bite", 55)
add("tdrive", "Talk Drive", 35)
add("tmouth", "Talk Mouth", 100, 0, 200)             # exaggerates how far the mouth moves
add("tubes", "Talk Tube", 40)
col("COMPUTER")
add("crate", "Comp Rate", 22, 3, 80, "Hz", "log")    # how often the chip changes its mind
whole("cbits", "Comp Bits", 3, 1, 8)
add("ccrush", "Comp Crush", 30)
add("cbuzz", "Comp Buzz", 40)
col("BEAT")
choice("beat", "Beat", BEATS, 0)
add("bgate", "Beat Gate", 0)                         # the drum pattern chops whatever voice is speaking
add("bdecay", "Beat Decay", 180, 10, 2000, "ms", "log")
add("bswing", "Beat Swing", 0)

page("FILTER")
col("BANK")
choice("bands", "Bands", BANDS, 3)
add("width", "Band Width", 50)
add("tilt", "Tilt", 0, -100, 100)
add("spread", "Spread", 40)
col("PATCH")
choice("patch", "Patch", PATCH, 0)                   # which voice band opens which synth band
add("pamt", "Patch Amount", 100)
add("stretch", "Stretch", 0, -100, 100)
add("reso", "Ring On", 0)                            # bands keep ringing after the word
col("MOTION")
add("mdepth", "Motion", 0, -100, 100)                # an LFO moves Shift
add("mrate", "Motion Rate", 0.4, 0.02, 20, "Hz", "log", dec=2)
choice("msync", "Motion Sync", SYNC, 0)
choice("mshape", "Motion Shape", LSHAPES, 0)
col("SHIFTER")
add("fmix", "Shifter", 0)
add("fhz", "Shifter Hz", 30, -500, 500, "Hz")
add("ffb", "Shifter Repeat", 0, 0, 90)
add("fwide", "Shifter Wide", 0)

page("BANDS")
for c in range(4):
    col(("LOW", "LOW MIDS", "HIGH MIDS", "HIGH")[c])
    for r in range(4):
        add("l%d" % (4 * c + r + 1), "Band %d" % (4 * c + r + 1), 0, -36, 12, "dB", dec=1)

page("SYNTH")
col("OSC 1")
choice("o1wave", "Osc 1 Wave", WAVES, 0)
whole("o1oct", "Osc 1 Octave", 0, -2, 2)
add("o1shape", "Osc 1 Shape", 50)
add("o1lev", "Osc 1 Level", 80)
col("OSC 2")
choice("o2wave", "Osc 2 Wave", WAVES, 1)
whole("o2semi", "Osc 2 Semi", 0, -24, 24, "st")
add("o2det", "Osc 2 Detune", 9, -100, 100, "ct")
add("o2lev", "Osc 2 Level", 55)
col("MIX")
add("sub", "Sub", 20)
add("noise", "Noise", 8)
add("ring", "Ring Mod", 0)
add("fat", "Fat", 25)
col("SHAPE")
add("atk", "Attack", 4, 1, 8000, "ms", "log")
add("rel", "Release", 180, 5, 12000, "ms", "log")
add("glide", "Glide", 0, 0, 1000, "ms")
choice("kmode", "Keys", KEYS, 0)                     # Drone: the last chord goes on without hands

page("PLAY")
col("CHORD KEYS")
choice("chord", "Chord", CHORDS, 0)
choice("ckey", "Chord Key", CKEYS, 0)
choice("voicing", "Chord Voicing", VOICINGS, 0)
add("strum", "Chord Strum", 0, 0, 400, "ms")
col("VIBRATO")
add("vib", "Vibrato", 0)
add("vrate", "Vibrato Rate", 5.4, 0.1, 12, "Hz", "log", dec=2)
add("vdelay", "Vibrato Delay", 300, 0, 5000, "ms")
choice("wheel", "Wheel", WHEEL, 0)
col("KEYS")
whole("octave", "Octave", 0, -3, 3)
add("tune", "Fine Tune", 0, -100, 100, "ct")
whole("bend", "Bend", 2, 1, 24, "st")
add("vel", "Velocity", 20)
col("MASTER")
add("low", "Low", 0, -12, 12, "dB", dec=1)
add("high", "High", 0, -12, 12, "dB", dec=1)
add("wide", "Width", 100, 0, 200)
add("drive", "Drive", 0)

page("SPACE")
col("ENSEMBLE")
choice("ens", "Ensemble", ENS, 1)
add("ensdepth", "Ensemble Depth", 45)
add("ensrate", "Ensemble Speed", 100, 25, 400, "%", "log")
add("enstone", "Ensemble Tone", 75)
col("PHASER")
add("pmix", "Phaser", 0)
add("prate", "Phaser Rate", 0.25, 0.02, 8, "Hz", "log", dec=2)
add("pfb", "Phaser Feedback", 45)
add("pcol", "Phaser Colour", 45)
col("ECHO")
add("dmix", "Echo", 0)
choice("dtime", "Echo Time", DIVS, 3)
add("dfb", "Echo Repeat", 40, 0, 95)
add("dtone", "Echo Tone", 55)
col("REVERB")
add("rmix", "Reverb", 14)
add("rsize", "Reverb Size", 50)
add("rdamp", "Reverb Damp", 40)
add("rmod", "Reverb Mod", 30)

# BENT: the eight house bends. Bend at Stock = every knob here ignored, output bit for bit the same.
page("BENT")
col("THE VOICE BOX")
add("b_cross", "Cross", 0)                           # alligator leads between the band wires
add("b_leak", "Leak", 0)                             # tired capacitors: bands stick open
add("b_howl", "Howl", 0)                             # the loudspeaker talks back into the ear
add("b_starve", "Starve", 0)                         # a flat battery
col("THE SPEECH CHIP")
add("b_xtal", "Xtal", 0)                             # a finger on the crystal
add("b_rot", "Bit Rot", 0)                           # wrong addresses in the speech ROM
choice("b_rom", "ROM", ROM, 0)
choice("bent", "Bend", BEND, 0)

# Display parameters, appended after the sound. Not on a Q-Link, not automatable, no value text; the engine sets them.
BARS, EYES, CURSOR = 7, 10, 9                        # frames of each kind (a mouth column lights 0..6 rows out from its middle)
page("LIVE")
col("LIVE")
for n in range(1, 17):
    add("bar%d" % n, "Mouth %d" % n, 0, 0, 1, "")
add("eyes", "Eyes", 0, 0, 1, "")
add("bulb", "Bulb", 0, 0, 1, "")
add("cursor", "Cursor", 0, 0, 1, "")

ID = {p[0]: i for i, p in enumerate(params)}
SOUND = ID["bar1"]       # number of sound parameters (programs set these)
# VOX in its order on screen: TALK, ROBOTS, OUT (ensemble, echo, reverb from SPACE, and the volume)
pages["VOX"] = pages["VOX"][1:] + [("OUT", [ID["ens"], ID["dmix"], ID["rmix"]] + out)]
del pages["LIVE"]
TABS = [("VOX", 0, 0), ("SPEAK", 1, 0), ("EARS", 1, 1), ("ROBOTS", 2, 0), ("FILTER", 2, 1), ("BANDS", 2, 2),
        ("SYNTH", 3, 0), ("PLAY", 3, 1), ("SPACE", 4, 0), ("BENT", 5, 0)]


def generate():
    path = root / "plugin.json"
    p = json.loads(path.read_text()) if path.exists() else {}
    p.update({"name": "Voxbotz", "manufacturer": "GreasyCratez", "author": "GreasyCratez", "version": VERSION, "sdk-version": "1.2", "format": "vst2",
              "kind": "instrument", "uid": UID, "numInputs": 0, "numOutputs": 2, "category": "Synth",
              "file32": "VST/voxbotz-arm32.so", "file64": "VST/voxbotz-arm64.so", "description": DESCRIPTION,
              "url": "https://greasy.wtf/cratez", "license": "MIT"})
    path.write_text(json.dumps(p, indent=2) + "\n")
    enum = ", ".join("k" + a[0] for a in params)
    counts = "constexpr int kSound = k%s, BARS = %d, EYES = %d, CURSOR = %d, NWORDS = %d;" % (params[SOUND][0], BARS, EYES, CURSOR, len(WORDS))
    src = ["// Written by tools/panel.py: do not edit. The order and the ids are permanent.", "#pragma once",
           '#include "mpc_plugin.h"', "namespace vb {", "enum Param { " + enum + ", Count };", counts,
           "constexpr const char* wordNames[NWORDS] = {" + ",".join(json.dumps(w) for w in WORDS) + "};",
           "inline std::vector<std::string> wordList() { return std::vector<std::string>(wordNames, wordNames + NWORDS); }",
           "inline mpc::Param descriptor(int i) {", "    switch (i) {"]
    for i, (id, name, v, lo, hi, u, k, c, dec) in enumerate(params):
        a = '%s,%s,%s,""' % (lo, hi, v)                       # the unit is part of the value's text (unitOf), so no host shows it twice
        if k in ("float", "log"):
            a += ",%d" % dec
        if k == "choice":
            a = ("wordList()" if c is WORDS else "{" + ",".join(json.dumps(t) for t in c) + "}") + "," + str(v)
        src.append('    case %d: return mpc::%sParam("%s","%s",%s);' % (i, k, id, name, a))
    (root / "src/vb_params.h").write_text("\n".join(src + ["    default: return {};", "    }", "}",
        "constexpr const char* unitOf[] = {" + ",".join('"%s"' % p[5] for p in params) + "};", "}"]) + "\n")
    print("panel: %d parameters (%d sound + %d display), %d pages, %d words" % (len(params), SOUND, len(params) - SOUND, len(TABS), len(WORDS) - 1))


if __name__ == "__main__":
    generate()
