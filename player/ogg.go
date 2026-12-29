package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"io"
	"math"
	"math/bits"

	"github.com/jfreymuth/oggvorbis"
)

const (
	maxVorbisHeaderBytes   = 64 << 10
	maxVorbisComments      = 256
	maxCodebookEntries     = 65536
	maxCodebookDims        = 256
	maxCodebookValues      = 131072
	maxTotalCodebookValues = 262144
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

// validateOggVorbis validates Ogg container framing, page CRC-32 checksums,
// single-stream structure, EOS granule position, and all three Vorbis header
// packets (identification, comment metadata bounds, and bounded codebook setup)
// before handing the stream to the third-party decoder.
func validateOggVorbis(data []byte, expectedSamples int) error {
	if len(data) < 58 || !bytes.Equal(data[:4], []byte("OggS")) {
		return fmt.Errorf("audio.ogg is not an Ogg stream")
	}
	var (
		offset      int
		serial      uint32
		pageIndex   uint32
		sawEOS      bool
		lastGranule int64
		inPacket    bool
		headers     [][]byte
		curPacket   []byte
	)
	for offset < len(data) {
		if sawEOS {
			return fmt.Errorf("audio.ogg contains trailing data after end of stream")
		}
		if offset+27 > len(data) || !bytes.Equal(data[offset:offset+4], []byte("OggS")) {
			return fmt.Errorf("audio.ogg has a malformed Ogg page header")
		}
		if data[offset+4] != 0 {
			return fmt.Errorf("audio.ogg uses an unsupported Ogg version")
		}
		headerType := data[offset+5]
		if headerType&^0x07 != 0 {
			return fmt.Errorf("audio.ogg has invalid Ogg page flags")
		}
		granule := int64(binary.LittleEndian.Uint64(data[offset+6 : offset+14]))
		pageSerial := binary.LittleEndian.Uint32(data[offset+14 : offset+18])
		pageSeq := binary.LittleEndian.Uint32(data[offset+18 : offset+22])
		wantCRC := binary.LittleEndian.Uint32(data[offset+22 : offset+26])
		nseg := int(data[offset+26])

		tableEnd := offset + 27 + nseg
		if tableEnd > len(data) {
			return fmt.Errorf("audio.ogg has a truncated segment table")
		}
		bodyLen := 0
		for _, seg := range data[offset+27 : tableEnd] {
			bodyLen += int(seg)
		}
		bodyStart := tableEnd
		bodyEnd := bodyStart + bodyLen
		if bodyEnd > len(data) {
			return fmt.Errorf("audio.ogg has a truncated page body")
		}
		if oggPageCRC(data[offset:bodyEnd]) != wantCRC {
			return fmt.Errorf("audio.ogg page %d has an invalid CRC checksum", pageIndex)
		}

		continued := headerType&0x01 != 0
		bos := headerType&0x02 != 0
		eos := headerType&0x04 != 0

		if pageIndex == 0 {
			if !bos || continued || eos {
				return fmt.Errorf("audio.ogg first page has invalid header flags")
			}
			serial = pageSerial
		} else {
			if bos || pageSerial != serial {
				return fmt.Errorf("audio.ogg must be a single unchained Vorbis stream")
			}
			if continued != inPacket {
				return fmt.Errorf("audio.ogg packet continuation flag mismatch")
			}
		}
		if pageSeq != pageIndex {
			return fmt.Errorf("audio.ogg page sequence mismatch")
		}

		// Reassemble the first three packets (Vorbis ID, comment, setup) with
		// strict size limits so malformed headers cannot cause huge allocations.
		segOff := bodyStart
		for _, seg := range data[offset+27 : tableEnd] {
			segLen := int(seg)
			if len(headers) < 3 {
				if len(curPacket)+segLen > maxVorbisHeaderBytes {
					return fmt.Errorf("audio.ogg Vorbis header exceeds %d KiB limit", maxVorbisHeaderBytes>>10)
				}
				curPacket = append(curPacket, data[segOff:segOff+segLen]...)
			}
			segOff += segLen
			if seg < 255 {
				inPacket = false
				if len(headers) < 3 {
					headers = append(headers, curPacket)
					curPacket = nil
				}
			} else {
				inPacket = true
			}
		}
		if pageIndex == 0 && (len(headers) != 1 || inPacket) {
			return fmt.Errorf("audio.ogg identification header must occupy page 0 alone")
		}
		if eos {
			if inPacket {
				return fmt.Errorf("audio.ogg ends with an incomplete packet")
			}
			sawEOS = true
			lastGranule = granule
		}
		offset = bodyEnd
		pageIndex++
	}
	if !sawEOS || len(headers) < 3 {
		return fmt.Errorf("audio.ogg is incomplete or missing Vorbis headers")
	}
	if lastGranule != int64(expectedSamples) {
		return fmt.Errorf("audio.ogg sample count (%d) does not match loop (%d)", lastGranule, expectedSamples)
	}
	if err := validateVorbisIdent(headers[0]); err != nil {
		return err
	}
	if err := validateVorbisComment(headers[1]); err != nil {
		return err
	}
	return validateVorbisSetup(headers[2])
}

func validateVorbisIdent(p []byte) error {
	if len(p) != 30 || !bytes.Equal(p[:7], []byte("\x01vorbis")) {
		return fmt.Errorf("audio.ogg has an invalid Vorbis identification header")
	}
	if binary.LittleEndian.Uint32(p[7:11]) != 0 {
		return fmt.Errorf("audio.ogg uses an unsupported Vorbis version")
	}
	if p[11] != 2 || binary.LittleEndian.Uint32(p[12:16]) != 48000 {
		return fmt.Errorf("audio.ogg must be 48 kHz stereo Vorbis")
	}
	bs0 := p[28] & 0x0F
	bs1 := p[28] >> 4
	if bs0 < 6 || bs1 > 13 || bs0 > bs1 || p[29]&1 == 0 {
		return fmt.Errorf("audio.ogg has invalid Vorbis block sizes or framing")
	}
	return nil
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

// validateVorbisSetup checks that the Vorbis setup header's codebook tables
// stay within strict entry and dimension bounds before the decoder allocates them.
func validateVorbisSetup(p []byte) error {
	if len(p) < 8 || len(p) > maxVorbisHeaderBytes || !bytes.Equal(p[:7], []byte("\x05vorbis")) {
		return fmt.Errorf("audio.ogg has an invalid or oversized Vorbis setup header")
	}
	br := vorbisBits{data: p[7:]}
	codebookCount := int(br.read(8)) + 1
	if br.eof {
		return fmt.Errorf("audio.ogg setup header truncated")
	}
	var totalValues uint64
	for cb := 0; cb < codebookCount; cb++ {
		if br.read(24) != 0x564342 || br.eof {
			return fmt.Errorf("audio.ogg codebook %d missing sync pattern", cb)
		}
		dims := br.read(16)
		entries := br.read(24)
		if br.eof || entries == 0 || entries > maxCodebookEntries || dims > maxCodebookDims {
			return fmt.Errorf("audio.ogg codebook %d dimensions or entry count out of bounds", cb)
		}
		ordered := br.read(1) == 1
		if !ordered {
			sparse := br.read(1) == 1
			for i := uint32(0); i < entries; i++ {
				if !sparse || br.read(1) == 1 {
					br.read(5)
				}
				if br.eof {
					return fmt.Errorf("audio.ogg codebook %d truncated", cb)
				}
			}
		} else {
			curLen := br.read(5) + 1
			for cur := uint32(0); cur < entries; {
				if curLen > 32 {
					return fmt.Errorf("audio.ogg codebook %d invalid ordered lengths", cb)
				}
				num := br.read(uint(bits.Len32(entries - cur)))
				if br.eof || uint64(cur)+uint64(num) > uint64(entries) {
					return fmt.Errorf("audio.ogg codebook %d invalid ordered count", cb)
				}
				cur += num
				curLen++
			}
		}
		lookupType := br.read(4)
		if br.eof || lookupType > 2 {
			return fmt.Errorf("audio.ogg codebook %d unsupported lookup type", cb)
		}
		if lookupType == 1 || lookupType == 2 {
			if dims == 0 {
				return fmt.Errorf("audio.ogg codebook %d has zero dimensions for lookup", cb)
			}
			vals := uint64(entries) * uint64(dims)
			if vals > maxCodebookValues {
				return fmt.Errorf("audio.ogg codebook %d lookup table too large", cb)
			}
			totalValues += vals
			if totalValues > maxTotalCodebookValues {
				return fmt.Errorf("audio.ogg combined codebook tables too large")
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
				return fmt.Errorf("audio.ogg codebook %d multiplicand count out of bounds", cb)
			}
			br.skip(multCount * uint64(valueBits))
			if br.eof {
				return fmt.Errorf("audio.ogg codebook %d lookup data truncated", cb)
			}
		}
	}
	return nil
}

// decodeOgg validates and decodes a 48 kHz stereo Ogg Vorbis stream into
// signed 16-bit little-endian stereo PCM, enforcing exact loop length and
// preventing panics or unbounded allocations on malformed inputs.
func decodeOgg(data []byte, expectedSamples int) (pcm []byte, err error) {
	if err = validateOggVorbis(data, expectedSamples); err != nil {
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
	for {
		n, readErr := r.Read(chunk[:])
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
	}
	if got != expectedFloats {
		return nil, fmt.Errorf("audio.ogg length mismatch: got %d samples, want %d", got/2, expectedSamples)
	}
	return pcm, nil
}
