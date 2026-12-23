# Third-party material

## Flite (the robot's words)

`src/vb_rom.h` holds band levels measured (by `tools/speech_rom.cpp`) from words spoken by Flite, through the `flite`
filter of FFmpeg, with its voices awb, rms, slt and kal16. No recording is shipped, only the measurements.

> Language Technologies Institute, Carnegie Mellon University. Copyright (c) 1999-2016. All Rights Reserved.
> Permission is hereby granted, free of charge, to use and distribute this software and its documentation without
> restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense,
> and/or sell copies of this work, and to permit persons to whom this work is furnished to do so, subject to the
> following conditions: 1. The code must retain the above copyright notice, this list of conditions and the following
> disclaimer. 2. Any modifications must be clearly marked as such. 3. Original authors' names are not deleted.
> 4. The authors' names are not used to endorse or promote products derived from this software without specific prior
> written permission. CARNEGIE MELLON UNIVERSITY AND THE CONTRIBUTORS TO THIS WORK DISCLAIM ALL WARRANTIES WITH REGARD
> TO THIS SOFTWARE.

What was modified: everything. The words were analysed into 24 levels every 10 ms, trimmed and levelled.

## Fonts (in the pictures only)

Barlow Semi Condensed and Titillium Web, SIL Open Font License 1.1 (`tools/fonts/`).
