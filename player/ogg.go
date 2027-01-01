package main

import (
	"bytes"
	"context"
	"encoding/binary"
	"fmt"
	"io"
	"math"
	"math/bits"

	"github.com/jfreymuth/oggvorbis"
)

const (
	maxVorbisHeaderBytes    = 64 << 10
	maxVorbisComments       = 256
	maxCodebookEntries      = 65536
	maxTotalCodebookEntries = 65536
	maxCodebookDims         = 256
	maxCodebookValues       = 131072
	maxTotalCodebookValues  = 262144
	maxFloor1Points         = 65
)

var oggCRCTable = func() [256]uint32 {
	var t [256]uint32
	for i := range t {
		r := uint32(i) << 24
		for j := 0; j < 8; j++ {
			if r&0x80000000 != 0 {
				r = (r << 1) ^ 0x04c11db7
			} else {
				r <<= 1
			}
		}
		t[i] = r
	}
	return t
}()

func oggPageCRC(page []byte) uint32 {
	var crc uint32
	for i, b := range page {
		if i >= 22 && i < 26 {
			b = 0
		}
		crc = (crc << 8) ^ oggCRCTable[byte(crc>>24)^b]
	}
	return crc
}

type vorbisSetupInfo struct {
	modeCount int
}

// validateOggVorbis validates Ogg container framing, page CRC-32 checksums,
// single-stream structure, EOS granule position, all three Vorbis header
// packets (identification, bounded comment metadata, and full setup validation
// including Huffman trees, floors, residues, mappings and modes), and basic
// audio packet bounds before handing the stream to the third-party decoder.
func validateOggVorbis(data []byte, expectedSamples int) (int, error) {
	if len(data) < 58 || !bytes.Equal(data[:4], []byte("OggS")) {
		return 0, fmt.Errorf("audio.ogg is not an Ogg stream")
	}
	maxAudioPackets := expectedSamples/32 + 64
	var (
		offset        int
		serial        uint32
		pageIndex     uint32
		sawEOS        bool
		lastGranule   int64
		inPacket      bool
		headers       [][]byte
		curPacket     []byte
		curAudioLen   int
		curAudioFirst byte
		audioPackets  int
		blocksize1    int
		setupInfo     vorbisSetupInfo
		headersParsed bool
	)
	for offset < len(data) {
		if sawEOS {
			return 0, fmt.Errorf("audio.ogg contains trailing data after end of stream")
		}
		if offset+27 > len(data) || !bytes.Equal(data[offset:offset+4], []byte("OggS")) {
			return 0, fmt.Errorf("audio.ogg has a malformed Ogg page header")
		}
		if data[offset+4] != 0 {
			return 0, fmt.Errorf("audio.ogg uses an unsupported Ogg version")
		}
		headerType := data[offset+5]
		if headerType&^0x07 != 0 {
			return 0, fmt.Errorf("audio.ogg has invalid Ogg page flags")
		}
		granule := int64(binary.LittleEndian.Uint64(data[offset+6 : offset+14]))
		pageSerial := binary.LittleEndian.Uint32(data[offset+14 : offset+18])
		pageSeq := binary.LittleEndian.Uint32(data[offset+18 : offset+22])
		wantCRC := binary.LittleEndian.Uint32(data[offset+22 : offset+26])
		nseg := int(data[offset+26])

		tableEnd := offset + 27 + nseg
		if tableEnd > len(data) {
			return 0, fmt.Errorf("audio.ogg has a truncated segment table")
		}
		bodyLen := 0
		for _, seg := range data[offset+27 : tableEnd] {
			bodyLen += int(seg)
		}
		bodyStart := tableEnd
		bodyEnd := bodyStart + bodyLen
		if bodyEnd > len(data) {
			return 0, fmt.Errorf("audio.ogg has a truncated page body")
		}
		if oggPageCRC(data[offset:bodyEnd]) != wantCRC {
			return 0, fmt.Errorf("audio.ogg page %d has an invalid CRC checksum", pageIndex)
		}

		continued := headerType&0x01 != 0
		bos := headerType&0x02 != 0
		eos := headerType&0x04 != 0

		if pageIndex == 0 {
			if !bos || continued || eos {
				return 0, fmt.Errorf("audio.ogg first page has invalid header flags")
			}
			serial = pageSerial
		} else {
			if bos || pageSerial != serial {
				return 0, fmt.Errorf("audio.ogg must be a single unchained Vorbis stream")
			}
			if continued != inPacket {
				return 0, fmt.Errorf("audio.ogg packet continuation flag mismatch")
			}
		}
		if pageSeq != pageIndex {
			return 0, fmt.Errorf("audio.ogg page sequence mismatch")
		}

		segOff := bodyStart
		for _, seg := range data[offset+27 : tableEnd] {
			segLen := int(seg)
			if len(headers) < 3 {
				if len(curPacket)+segLen > maxVorbisHeaderBytes {
					return 0, fmt.Errorf("audio.ogg Vorbis header exceeds %d KiB limit", maxVorbisHeaderBytes>>10)
				}
				curPacket = append(curPacket, data[segOff:segOff+segLen]...)
			} else {
				if curAudioLen == 0 && segLen > 0 {
					curAudioFirst = data[segOff]
				}
				curAudioLen += segLen
			}
			segOff += segLen
			if seg < 255 {
				inPacket = false
				if len(headers) < 3 {
					headers = append(headers, curPacket)
					curPacket = nil
					if len(headers) == 3 {
						var err error
						blocksize1, err = validateVorbisIdent(headers[0])
						if err != nil {
							return 0, err
						}
						if err := validateVorbisComment(headers[1]); err != nil {
							return 0, err
						}
						setupInfo, err = validateVorbisSetup(headers[2], blocksize1)
						if err != nil {
							return 0, err
						}
						headersParsed = true
					}
				} else {
					if err := validateAudioPacketHeader(curAudioLen, curAudioFirst, setupInfo.modeCount); err != nil {
						return 0, err
					}
					audioPackets++
					if audioPackets > maxAudioPackets {
						return 0, fmt.Errorf("audio.ogg exceeds maximum audio packet count")
					}
					curAudioLen = 0
					curAudioFirst = 0
				}
			} else {
				inPacket = true
			}
		}
		if pageIndex == 0 && (len(headers) != 1 || inPacket) {
			return 0, fmt.Errorf("audio.ogg identification header must occupy page 0 alone")
		}
		if eos {
			if inPacket {
				return 0, fmt.Errorf("audio.ogg ends with an incomplete packet")
			}
			sawEOS = true
			lastGranule = granule
		}
		offset = bodyEnd
		pageIndex++
	}
	if !sawEOS || !headersParsed {
		return 0, fmt.Errorf("audio.ogg is incomplete or missing Vorbis headers")
	}
	if expectedSamples > 0 && audioPackets < 2 {
		return 0, fmt.Errorf("audio.ogg has too few audio packets")
	}
	if lastGranule != int64(expectedSamples) {
		return 0, fmt.Errorf("audio.ogg sample count (%d) does not match loop (%d)", lastGranule, expectedSamples)
	}
	return audioPackets, nil
}

func validateAudioPacketHeader(pktLen int, firstByte byte, modeCount int) error {
	if pktLen < 1 {
		return fmt.Errorf("audio.ogg contains an empty audio packet")
	}
	if firstByte&1 != 0 {
		return fmt.Errorf("audio.ogg contains a non-audio packet after headers")
	}
	modeBits := uint(bits.Len32(uint32(modeCount - 1)))
	if modeBits > 0 {
		mode := int((firstByte >> 1) & ((1 << modeBits) - 1))
		if mode >= modeCount {
			return fmt.Errorf("audio.ogg audio packet references invalid mode %d", mode)
		}
	}
	return nil
}

func validateVorbisIdent(p []byte) (int, error) {
	if len(p) != 30 || !bytes.Equal(p[:7], []byte("\x01vorbis")) {
		return 0, fmt.Errorf("audio.ogg has an invalid Vorbis identification header")
	}
	if binary.LittleEndian.Uint32(p[7:11]) != 0 {
		return 0, fmt.Errorf("audio.ogg uses an unsupported Vorbis version")
	}
	if p[11] != 2 || binary.LittleEndian.Uint32(p[12:16]) != 48000 {
		return 0, fmt.Errorf("audio.ogg must be 48 kHz stereo Vorbis")
	}
	bs0 := p[28] & 0x0F
	bs1 := p[28] >> 4
	if bs0 < 6 || bs1 > 13 || bs0 > bs1 || p[29]&1 == 0 {
		return 0, fmt.Errorf("audio.ogg has invalid Vorbis block sizes or framing")
	}
	return 1 << bs1, nil
}

func validateVorbisComment(p []byte) error {
	if len(p) < 16 || len(p) > maxVorbisHeaderBytes || !bytes.Equal(p[:7], []byte("\x03vorbis")) {
		return fmt.Errorf("audio.ogg has an invalid or oversized Vorbis comment header")
	}
	pos := 7
	vendorLen := binary.LittleEndian.Uint32(p[pos : pos+4])
	pos += 4
	if uint64(vendorLen) > uint64(len(p)-pos) {
		return fmt.Errorf("audio.ogg vendor string length exceeds packet bounds")
	}
	pos += int(vendorLen)
	if pos+4 > len(p) {
		return fmt.Errorf("audio.ogg comment header truncated before comment count")
	}
	numComments := binary.LittleEndian.Uint32(p[pos : pos+4])
	pos += 4
	if numComments > maxVorbisComments {
		return fmt.Errorf("audio.ogg exceeds %d Vorbis comments", maxVorbisComments)
	}
	for i := uint32(0); i < numComments; i++ {
		if pos+4 > len(p) {
			return fmt.Errorf("audio.ogg comment header truncated")
		}
		cLen := binary.LittleEndian.Uint32(p[pos : pos+4])
		pos += 4
		if uint64(cLen) > uint64(len(p)-pos) {
			return fmt.Errorf("audio.ogg comment entry exceeds packet bounds")
		}
		pos += int(cLen)
	}
	if pos >= len(p) || p[pos]&1 == 0 {
		return fmt.Errorf("audio.ogg comment header missing framing bit")
	}
	return nil
}

type vorbisBits struct {
	data   []byte
	bitPos uint64
	eof    bool
}

func (b *vorbisBits) read(n uint) uint32 {
	if n == 0 {
		return 0
	}
	if b.eof || b.bitPos+uint64(n) > uint64(len(b.data))*8 {
		b.eof = true
		return 0
	}
	var out uint32
	for i := uint(0); i < n; i++ {
		byteIdx := b.bitPos >> 3
		bitIdx := b.bitPos & 7
		if (b.data[byteIdx]>>bitIdx)&1 != 0 {
			out |= 1 << i
		}
		b.bitPos++
	}
	return out
}

func (b *vorbisBits) skip(n uint64) {
	if b.eof || n > uint64(len(b.data))*8-b.bitPos {
		b.eof = true
		return
	}
	b.bitPos += n
}

type codebookMeta struct {
	dims       uint32
	entries    uint32
	lookupType uint32
	usable     bool
}

// validateVorbisSetup validates the entire Vorbis setup packet before handing
// it to the third-party decoder: positive codebook dimensions, aggregate
// codebook allocation bounds, complete Huffman trees (Kraft equality), time
// transforms, floor0/floor1 definitions, residue ordering and codebook refs,
// mapping channel/submap refs, and mode mappings.
func validateVorbisSetup(p []byte, blocksize1 int) (vorbisSetupInfo, error) {
	var info vorbisSetupInfo
	if len(p) < 8 || len(p) > maxVorbisHeaderBytes || !bytes.Equal(p[:7], []byte("\x05vorbis")) {
		return info, fmt.Errorf("audio.ogg has an invalid or oversized Vorbis setup header")
	}
	br := vorbisBits{data: p[7:]}

	// 1. Codebooks
	codebookCount := int(br.read(8)) + 1
	if br.eof {
		return info, fmt.Errorf("audio.ogg setup header truncated")
	}
	books := make([]codebookMeta, codebookCount)
	var totalEntries uint64
	var totalValues uint64
	const fullKraft = uint64(1) << 32

	for cb := 0; cb < codebookCount; cb++ {
		if br.read(24) != 0x564342 || br.eof {
			return info, fmt.Errorf("audio.ogg codebook %d missing sync pattern", cb)
		}
		dims := br.read(16)
		entries := br.read(24)
		if br.eof || dims == 0 || dims > maxCodebookDims || entries == 0 || entries > maxCodebookEntries {
			return info, fmt.Errorf("audio.ogg codebook %d dimensions or entry count out of bounds", cb)
		}
		totalEntries += uint64(entries)
		if totalEntries > maxTotalCodebookEntries {
			return info, fmt.Errorf("audio.ogg combined codebook entries exceed limit")
		}

		var usedCount uint32
		var kraftSum uint64
		ordered := br.read(1) == 1
		if !ordered {
			sparse := br.read(1) == 1
			for i := uint32(0); i < entries; i++ {
				if !sparse || br.read(1) == 1 {
					length := br.read(5) + 1
					if br.eof {
						return info, fmt.Errorf("audio.ogg codebook %d truncated", cb)
					}
					usedCount++
					kraftSum += uint64(1) << (32 - length)
					if kraftSum > fullKraft {
						return info, fmt.Errorf("audio.ogg codebook %d Huffman tree is oversubscribed", cb)
					}
				} else if br.eof {
					return info, fmt.Errorf("audio.ogg codebook %d truncated", cb)
				}
			}
		} else {
			curLen := br.read(5) + 1
			for cur := uint32(0); cur < entries; {
				if curLen > 32 {
					return info, fmt.Errorf("audio.ogg codebook %d invalid ordered lengths", cb)
				}
				num := br.read(uint(bits.Len32(entries - cur)))
				if br.eof || uint64(cur)+uint64(num) > uint64(entries) {
					return info, fmt.Errorf("audio.ogg codebook %d invalid ordered count", cb)
				}
				if num > 0 {
					usedCount += num
					step := uint64(1) << (32 - curLen)
					if uint64(num) > (fullKraft-kraftSum)/step {
						return info, fmt.Errorf("audio.ogg codebook %d Huffman tree is oversubscribed", cb)
					}
					kraftSum += uint64(num) * step
				}
				cur += num
				curLen++
			}
		}

		// A referenced codebook must form a complete binary Huffman tree so
		// huffmanCode.Lookup never hits an empty slot (0) and loops forever.
		// Unused codebooks (usedCount == 0) are tolerated only if unreferenced.
		usable := false
		if usedCount > 0 {
			if usedCount < 2 || entries < 2 || kraftSum != fullKraft {
				return info, fmt.Errorf("audio.ogg codebook %d has an incomplete Huffman tree", cb)
			}
			usable = true
		}

		lookupType := br.read(4)
		if br.eof || lookupType > 2 {
			return info, fmt.Errorf("audio.ogg codebook %d unsupported lookup type", cb)
		}
		if lookupType == 1 || lookupType == 2 {
			vals := uint64(entries) * uint64(dims)
			if vals > maxCodebookValues {
				return info, fmt.Errorf("audio.ogg codebook %d lookup table too large", cb)
			}
			totalValues += vals
			if totalValues > maxTotalCodebookValues {
				return info, fmt.Errorf("audio.ogg combined codebook tables too large")
			}
			br.skip(64) // min value (32) + delta value (32)
			valueBits := br.read(4) + 1
			br.skip(1) // sequence_p
			var multCount uint64
			if lookupType == 1 {
				multCount = uint64(math.Floor(math.Pow(float64(entries), 1.0/float64(dims))))
			} else {
				multCount = vals
			}
			if multCount == 0 || multCount > maxCodebookValues {
				return info, fmt.Errorf("audio.ogg codebook %d multiplicand count out of bounds", cb)
			}
			br.skip(multCount * uint64(valueBits))
			if br.eof {
				return info, fmt.Errorf("audio.ogg codebook %d lookup data truncated", cb)
			}
		}
		books[cb] = codebookMeta{dims: dims, entries: entries, lookupType: lookupType, usable: usable}
	}

	// 2. Time domain transforms (all reserved zero in Vorbis I)
	transformCount := int(br.read(6)) + 1
	for i := 0; i < transformCount; i++ {
		if br.read(16) != 0 || br.eof {
			return info, fmt.Errorf("audio.ogg invalid time domain transform")
		}
	}

	// 3. Floors
	floorCount := int(br.read(6)) + 1
	if br.eof {
		return info, fmt.Errorf("audio.ogg setup header truncated before floors")
	}
	for fl := 0; fl < floorCount; fl++ {
		floorType := br.read(16)
		if br.eof {
			return info, fmt.Errorf("audio.ogg floor %d truncated", fl)
		}
		switch floorType {
		case 0:
			order := br.read(8)
			rate := br.read(16)
			barkMapSize := br.read(16)
			ampBits := br.read(6)
			br.skip(8) // amplitude offset
			numBooks := int(br.read(4)) + 1
			if br.eof || order == 0 || rate == 0 || barkMapSize == 0 || ampBits == 0 || ampBits > 32 {
				return info, fmt.Errorf("audio.ogg floor0 %d has invalid parameters", fl)
			}
			for i := 0; i < numBooks; i++ {
				b := int(br.read(8))
				if br.eof || b >= codebookCount || !books[b].usable || books[b].lookupType == 0 {
					return info, fmt.Errorf("audio.ogg floor0 %d references invalid codebook %d", fl, b)
				}
			}
		case 1:
			partitions := int(br.read(5))
			if br.eof || partitions == 0 {
				return info, fmt.Errorf("audio.ogg floor1 %d has no partitions", fl)
			}
			partClassList := make([]int, partitions)
			maxClass := 0
			for i := 0; i < partitions; i++ {
				c := int(br.read(4))
				partClassList[i] = c
				if c > maxClass {
					maxClass = c
				}
			}
			if br.eof {
				return info, fmt.Errorf("audio.ogg floor1 %d truncated", fl)
			}
			classDims := make([]int, maxClass+1)
			for c := 0; c <= maxClass; c++ {
				dim := int(br.read(3)) + 1
				subclass := br.read(2)
				if subclass != 0 {
					mb := int(br.read(8))
					if br.eof || mb >= codebookCount || !books[mb].usable {
						return info, fmt.Errorf("audio.ogg floor1 %d references invalid masterbook %d", fl, mb)
					}
				}
				subCount := 1 << subclass
				for s := 0; s < subCount; s++ {
					raw := int(br.read(8))
					if br.eof {
						return info, fmt.Errorf("audio.ogg floor1 %d subclass book truncated", fl)
					}
					if raw > 0 {
						b := raw - 1
						if b >= codebookCount || !books[b].usable {
							return info, fmt.Errorf("audio.ogg floor1 %d references invalid subclass codebook %d", fl, b)
						}
					}
				}
				classDims[c] = dim
			}
			br.skip(2) // multiplier - 1
			rangebits := br.read(4)
			if br.eof || rangebits == 0 || rangebits > 15 {
				return info, fmt.Errorf("audio.ogg floor1 %d has invalid rangebits", fl)
			}
			limitX := uint32(1) << rangebits
			if int(limitX) > blocksize1/2 {
				return info, fmt.Errorf("audio.ogg floor1 %d x range exceeds blocksize", fl)
			}
			seenX := map[uint32]bool{0: true, limitX: true}
			xCount := 2
			for _, c := range partClassList {
				for j := 0; j < classDims[c]; j++ {
					xCount++
					if xCount > maxFloor1Points {
						return info, fmt.Errorf("audio.ogg floor1 %d exceeds %d points", fl, maxFloor1Points)
					}
					x := br.read(uint(rangebits))
					if br.eof || x == 0 || x >= limitX || seenX[x] {
						return info, fmt.Errorf("audio.ogg floor1 %d has invalid or duplicate x coordinate", fl)
					}
					seenX[x] = true
				}
			}
		default:
			return info, fmt.Errorf("audio.ogg floor %d uses unsupported type %d", fl, floorType)
		}
	}

	// 4. Residues
	residueCount := int(br.read(6)) + 1
	if br.eof {
		return info, fmt.Errorf("audio.ogg setup header truncated before residues")
	}
	for rs := 0; rs < residueCount; rs++ {
		resType := br.read(16)
		if br.eof || resType > 2 {
			return info, fmt.Errorf("audio.ogg residue %d uses unsupported type %d", rs, resType)
		}
		begin := br.read(24)
		end := br.read(24)
		partSize := br.read(24) + 1
		classifications := int(br.read(6)) + 1
		classbook := int(br.read(8))
		if br.eof {
			return info, fmt.Errorf("audio.ogg residue %d truncated", rs)
		}
		if begin > end {
			return info, fmt.Errorf("audio.ogg residue %d has begin (%d) > end (%d)", rs, begin, end)
		}
		if partSize == 0 || classbook >= codebookCount || !books[classbook].usable {
			return info, fmt.Errorf("audio.ogg residue %d references invalid classbook %d", rs, classbook)
		}
		cascades := make([]uint8, classifications)
		for i := 0; i < classifications; i++ {
			low := br.read(3)
			var high uint32
			if br.read(1) == 1 {
				high = br.read(5)
			}
			if br.eof {
				return info, fmt.Errorf("audio.ogg residue %d cascade truncated", rs)
			}
			cascades[i] = uint8(high*8 + low)
		}
		for i := 0; i < classifications; i++ {
			for pass := 0; pass < 8; pass++ {
				if cascades[i]&(1<<uint(pass)) != 0 {
					b := int(br.read(8))
					if br.eof || b >= codebookCount || !books[b].usable || books[b].lookupType == 0 {
						return info, fmt.Errorf("audio.ogg residue %d references invalid codebook %d", rs, b)
					}
				}
			}
		}
	}

	// 5. Mappings (audio.ogg is strictly stereo: 2 channels)
	const channels = 2
	mappingCount := int(br.read(6)) + 1
	if br.eof {
		return info, fmt.Errorf("audio.ogg setup header truncated before mappings")
	}
	for mp := 0; mp < mappingCount; mp++ {
		if br.read(16) != 0 || br.eof {
			return info, fmt.Errorf("audio.ogg mapping %d uses unsupported type", mp)
		}
		submaps := 1
		if br.read(1) == 1 {
			submaps = int(br.read(4)) + 1
		}
		if br.read(1) == 1 {
			couplingSteps := int(br.read(8)) + 1
			chBits := uint(bits.Len32(channels - 1))
			for s := 0; s < couplingSteps; s++ {
				mag := br.read(chBits)
				ang := br.read(chBits)
				if br.eof || mag >= channels || ang >= channels || mag == ang {
					return info, fmt.Errorf("audio.ogg mapping %d has invalid coupling step", mp)
				}
			}
		}
		if br.read(2) != 0 || br.eof {
			return info, fmt.Errorf("audio.ogg mapping %d reserved field non-zero", mp)
		}
		if submaps > 1 {
			for ch := 0; ch < channels; ch++ {
				mux := int(br.read(4))
				if br.eof || mux >= submaps {
					return info, fmt.Errorf("audio.ogg mapping %d channel mux out of range", mp)
				}
			}
		}
		for s := 0; s < submaps; s++ {
			br.skip(8) // reserved time configuration
			fl := int(br.read(8))
			rs := int(br.read(8))
			if br.eof || fl >= floorCount || rs >= residueCount {
				return info, fmt.Errorf("audio.ogg mapping %d submap references invalid floor or residue", mp)
			}
		}
	}

	// 6. Modes
	modeCount := int(br.read(6)) + 1
	if br.eof {
		return info, fmt.Errorf("audio.ogg setup header truncated before modes")
	}
	for md := 0; md < modeCount; md++ {
		br.skip(1) // blockflag
		winType := br.read(16)
		transType := br.read(16)
		mp := int(br.read(8))
		if br.eof || winType != 0 || transType != 0 || mp >= mappingCount {
			return info, fmt.Errorf("audio.ogg mode %d is invalid", md)
		}
	}

	if br.read(1) != 1 || br.eof {
		return info, fmt.Errorf("audio.ogg setup header missing framing bit")
	}
	info.modeCount = modeCount
	return info, nil
}

// decodeOgg validates and decodes a 48 kHz stereo Ogg Vorbis stream into
// signed 16-bit little-endian stereo PCM, enforcing exact loop length,
// guaranteed read progress, and protection against panics or unbounded
// allocations on malformed inputs.
func decodeOgg(data []byte, expectedSamples int) (pcm []byte, err error) {
	return decodeOggContext(context.Background(), data, expectedSamples)
}
func decodeOggContext(ctx context.Context, data []byte, expectedSamples int) (pcm []byte, err error) {
	audioPackets, err := validateOggVorbis(data, expectedSamples)
	if err != nil {
		return nil, err
	}
	defer func() {
		if recover() != nil {
			pcm = nil
			err = fmt.Errorf("audio.ogg decoder failed on malformed bitstream")
		}
	}()
	r, err := oggvorbis.NewReader(bytes.NewReader(data))
	if err != nil {
		return nil, err
	}
	if r.Channels() != 2 || r.SampleRate() != 48000 {
		return nil, fmt.Errorf("audio.ogg must be 48 kHz stereo")
	}
	if n := r.Length(); n > 0 && n != int64(expectedSamples) {
		return nil, fmt.Errorf("audio.ogg sample count does not match loop")
	}
	expectedFloats := expectedSamples * 2
	pcm = make([]byte, expectedSamples*4)
	var chunk [4096]float32
	got := 0
	maxReads := audioPackets + expectedFloats/len(chunk) + 64
	for reads := 0; ; reads++ {
		if ctx.Err() != nil {
			return nil, ctx.Err()
		}
		if reads > maxReads {
			return nil, fmt.Errorf("audio.ogg exceeded decode step limit")
		}
		n, readErr := r.Read(chunk[:])
		if n < 0 {
			return nil, fmt.Errorf("audio.ogg decoder returned negative sample count")
		}
		if n > 0 {
			if got+n > expectedFloats {
				return nil, fmt.Errorf("audio.ogg exceeds expected loop length")
			}
			for i := 0; i < n; i++ {
				s := float64(chunk[i])
				if math.IsNaN(s) {
					s = 0
				}
				v := math.Round(s * 32767)
				if v > 32767 {
					v = 32767
				} else if v < -32768 {
					v = -32768
				}
				binary.LittleEndian.PutUint16(pcm[(got+i)*2:], uint16(int16(v)))
			}
			got += n
		}
		if readErr == io.EOF {
			break
		}
		if readErr != nil {
			return nil, readErr
		}
		if n == 0 {
			return nil, fmt.Errorf("audio.ogg decoder stalled without making progress")
		}
	}
	if got != expectedFloats {
		return nil, fmt.Errorf("audio.ogg length mismatch: got %d samples, want %d", got/2, expectedSamples)
	}
	return pcm, nil
}
