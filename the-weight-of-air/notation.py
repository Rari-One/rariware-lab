"""Export the four voices on three organ staves as a readable MusicXML score."""
from xml.etree.ElementTree import Element, SubElement, indent, ElementTree
from score import BARS, BEAT, SECTIONS


def export(path):
    def field(parent, tag, value):
        SubElement(parent, tag).text = str(value)
    root = Element("score-partwise", version="4.0")
    field(SubElement(root, "work"), "work-title", "The Weight of Air")
    part = SubElement(SubElement(root, "part-list"), "score-part", id="P1")
    field(part, "part-name", "Pipe organ")
    music = SubElement(root, "part", id="P1")
    for bar, voices in enumerate(BARS):
        measure = SubElement(music, "measure", number=str(bar+1))
        if bar == 0:
            attrs = SubElement(measure, "attributes")
            field(attrs, "divisions", 2)
            field(SubElement(attrs, "key"), "fifths", 0)
            meter = SubElement(attrs, "time")
            field(meter, "beats", 4)
            field(meter, "beat-type", 4)
            field(attrs, "staves", 3)
            for staff, sign in enumerate(("G","F","F"), 1):
                clef = SubElement(attrs, "clef", number=str(staff))
                field(clef, "sign", sign)
                field(clef, "line", 2 if sign=="G" else 4)
        if bar % 4 == 0:
            direction = SubElement(measure, "direction", placement="above")
            field(SubElement(direction, "direction-type"), "words", SECTIONS[bar//4])
            if bar == 0:
                metro = SubElement(SubElement(direction,"direction-type"),"metronome")
                field(metro,"beat-unit","quarter")
                field(metro,"per-minute","66⅔")
                SubElement(direction,"sound",tempo=str(60/BEAT))
        for voice, part in enumerate(voices):
            if voice:
                field(SubElement(measure, "backup"), "duration", 8)
            for token in part.split():
                name, length = token.split(":")
                ticks = round(float(length)*2)
                note = SubElement(measure, "note")
                if name == "-":
                    SubElement(note, "rest")
                else:
                    pitch = SubElement(note, "pitch")
                    field(pitch, "step", name[0])
                    if len(name) == 3:
                        field(pitch, "alter", 1 if name[1]=="#" else -1)
                    field(pitch, "octave", name[-1])
                field(note, "duration", ticks)
                field(note, "voice", voice+1)
                field(note, "type", {1:"eighth",2:"quarter",3:"quarter",4:"half",6:"half",8:"whole"}[ticks])
                if ticks in (3,6):
                    SubElement(note, "dot")
                if voice in (1,2) and name != "-" and ticks<8:
                    field(note,"stem","up" if voice==1 else "down")
                field(note, "staff", (1,2,2,3)[voice])
        if bar == len(BARS)-1:
            field(SubElement(measure,"barline",location="right"),"bar-style","light-heavy")
    indent(root)
    ElementTree(root).write(path, encoding="UTF-8", xml_declaration=True)
