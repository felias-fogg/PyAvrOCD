#!/usr/bin/env python3
"""
Generates SVD files from the ATDF files in a given directory
Uses atdf2svd as its workhorse
"""

import os
import argparse
import textwrap
import subprocess
import re
import glob
import xml.etree.ElementTree as ET

def massage_register_captions(s):
    """
    Modify register captions so that they reflect the R/W permissions for the debugger.
    This is done on the entire text of an ATDF file loaded from disk.
    """
    return re.sub('<register(.*?)caption="(.*?)"(.*?)ocd-rw="R"(.*?)>',
                      '<register\\1caption="\\2 (read-only for debugger)"\\3ocd-rw=""\\4>',
                      re.sub('<register(.*?)caption="(.*?)"(.*?)ocd-rw=""(.*?)>',
                        '<register\\1caption="\\2 (write-only for debugger)"\\3ocd-rw=""\\4>', s))

def extend_with_comments(fname):
    """
    Read an ATDF file and write to disk with an additional file name extension of ".comments"
    """
    with open(fname, "r", encoding="utf-8") as f:
        atdf = f.read()
    with open(os.path.basename(fname) + ".comments", "w", encoding="utf-8") as f:
        f.write(massage_register_captions(atdf))

def massage_base_addresses(svd):
    """
    Change the base address to an address in SRAM space (for GCC).
    """
    return re.sub("<baseAddress>0x000(\\w+)</baseAddress>",
                      "<baseAddress>0x008\\1</baseAddress>", svd)

def scattered_masks(atdf_file):
    """
    The bitfields of an ATDF file whose mask is not one run of bits (WDP in WDTCSR is
    0x27, say), as {(register, field): mask}. A field of an SVD file can only be a run,
    and atdf2svd stretches such a field from its lowest to its highest bit, across the
    fields in between.
    """
    masks = {}
    for register in ET.parse(atdf_file).getroot().iter("register"):
        for field in register.iter("bitfield"):
            mask = int(field.get("mask"), 0)
            run = mask >> ((mask & -mask).bit_length() - 1) if mask else 0
            if run & (run + 1):
                key = (register.get("name"), field.get("name"))
                if masks.get(key, mask) != mask:
                    raise ValueError("%s: %s.%s has two different masks" % (atdf_file, *key))
                masks[key] = mask
    return masks

def runs(mask):
    """The runs of set bits in mask, lowest first, as (lowest bit, highest bit)"""
    result, bit = [], 0
    while mask >> bit:
        if mask >> bit & 1:
            low = bit
            while mask >> (bit + 1) & 1:
                bit += 1
            result.append((low, bit))
        bit += 1
    return result

def split_scattered_fields(svd, masks):
    """
    Replace each field of the SVD text that comes from a scattered mask by one field per
    run of bits. A piece is named after the bits of the field's value it holds (WDP with
    mask 0x27 becomes WDP2_0 at [2:0] and WDP3 at [5:5]), and loses the enumerated values,
    which belong to the whole field. Nothing else in the text changes. Returns the text and
    the number of fields split.
    """
    count = 0
    def register_block(reg):
        nonlocal count
        name = re.search(r"<name>(\w+)</name>", reg.group(0)).group(1)
        def field_block(fld):
            nonlocal count
            text = fld.group(0)
            fname = re.search(r"<name>(\w+)</name>", text).group(1)
            mask = masks.get((name, fname))
            if mask is None:
                return text
            count += 1
            plain = re.sub(r"\s*<enumeratedValues>.*?</enumeratedValues>", "", text, flags=re.S)
            plain = re.sub(r"\s*<writeConstraint>.*?</writeConstraint>", "", plain, flags=re.S)
            indent = re.match(r"[ \t]*", text).group(0)
            pieces, value_bit = [], 0
            for low, high in runs(mask):
                top = value_bit + high - low
                suffix = "%d" % value_bit if top == value_bit else "%d_%d" % (top, value_bit)
                which = "bit %d" % value_bit if top == value_bit else "bits %d..%d" % (top, value_bit)
                piece = plain.replace("<name>%s</name>" % fname, "<name>%s%s</name>" % (fname, suffix), 1)
                piece = re.sub(r"<description>(.*?)</description>",
                               lambda d, w=which: "<description>%s (%s of %s)</description>" % (d.group(1), w, fname),
                               piece, count=1, flags=re.S)
                piece = re.sub(r"<bitRange>\[\d+:\d+\]</bitRange>", "<bitRange>[%d:%d]</bitRange>" % (high, low), piece)
                pieces.append(piece.strip())
                value_bit = top + 1
            return indent + ("\n" + indent).join(pieces)
        return re.sub(r"[ \t]*<field>.*?</field>", field_block, reg.group(0), flags=re.S)
    svd = re.sub(r"<register>.*?</register>", register_block, svd, flags=re.S)
    return svd, count

def atdf_files(folders):
    """
    The ATDF files in folders (e.g. the family links Dx, mega, tiny ... in extras/atdf,
    each pointing to the current pack), by lower-case device name
    """
    files = {}
    for folder in folders:
        for f in glob.glob(os.path.join(folder, "*.atdf")):
            device = os.path.splitext(os.path.basename(f))[0].lower()
            if device in files:
                raise ValueError("%s is in %s and in %s" % (device, files[device], f))
            files[device] = f
    return files

def split_existing(atdf_folders):
    """Apply split_scattered_fields to the SVD files in the current folder"""
    atdf = atdf_files(atdf_folders)
    total = 0
    for svdfile in sorted(glob.glob("*.svd")):
        device = os.path.splitext(svdfile)[0]
        if device not in atdf:
            print("No ATDF file for %s" % svdfile)
            continue
        masks = scattered_masks(atdf[device])
        if not masks:
            continue
        with open(svdfile, encoding="utf-8") as f:
            svd = f.read()
        svd, count = split_scattered_fields(svd, masks)
        total += count
        with open(svdfile, "w", encoding="utf-8") as f:
            f.write(svd)
        print("%s: %d field(s) split" % (svdfile, count))
    print("%d field(s) split in all" % total)

def main():
    """
    Main function for the SVD generate utility
    """
    parser = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent('''\
    Harvests device data from a device data file (.atdf) for one device.

    The harvested data can be used to populate a device file in deviceinfo.devices
        '''))

    parser.add_argument("filename", nargs="?",
                        help="name (and path) of atdf file or path to folder with atdf files"
                        )
    parser.add_argument("--split-existing", nargs="+", metavar="ATDF_FOLDER",
                        help="only split the scattered fields of the SVD files in this folder, "
                        "with the masks from the ATDF files in these folders")

    arguments = parser.parse_args()
    if arguments.split_existing:
        split_existing(arguments.split_existing)
        return
    if not arguments.filename:
        parser.error("an ATDF file or folder is needed")

    if arguments.filename.endswith('.atdf'):
        extend_with_comments(arguments.filename)
        result = subprocess.run(['atdf2svd',
                                    '-a', 'keep_unsafe_cpu_registers',
                                    '-a', 'remove_fuse_and_lockbit',
                                     os.path.basename(arguments.filename) + ".comments"],
                                    stdout = subprocess.PIPE,
                                    text = True, check=True)
        os.remove(os.path.basename(arguments.filename) + ".comments")
        print(split_scattered_fields(massage_base_addresses(result.stdout),
                                     scattered_masks(arguments.filename))[0])
    else:
        for file in os.listdir(arguments.filename):
            if os.path.splitext(file)[1].lower() != ".atdf":
                print("Skipping %s" %  file)
                continue
            svdfile = os.path.splitext(file)[0].lower() + '.svd'
            print("Generating",svdfile,"...")
            extend_with_comments(arguments.filename + "/" + file)
            result = subprocess.run(['atdf2svd', '-a', 'keep_unsafe_cpu_registers',
                                    '-a', 'remove_fuse_and_lockbit',
                                    file + ".comments"
                                    ],
                                       stdout=subprocess.PIPE,
                                       check=True,
                                       text=True)
            with open(svdfile, 'w', encoding="utf-8") as f:
                f.write(split_scattered_fields(massage_base_addresses(result.stdout),
                                               scattered_masks(arguments.filename + "/" + file))[0])
            os.remove(file + ".comments")

if __name__ == "__main__":
    main()
