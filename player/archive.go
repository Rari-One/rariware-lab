package main

import (
	"archive/zip"
	"bytes"
	"context"
	"encoding/binary"
	"io"
)

// During directory parsing even a false record count must not cause
// unbounded reads. Keep cancellation checks active for member reads too.
type archiveInput struct {
	ctx       context.Context
	file      io.ReaderAt
	remaining int
}

func (r *archiveInput) ReadAt(b []byte, off int64) (int, error) {
	if err := r.ctx.Err(); err != nil {
		return 0, err
	}
	if r.remaining >= 0 {
		if len(b) > r.remaining {
			return 0, zip.ErrFormat
		}
		r.remaining -= len(b)
	}
	return r.file.ReadAt(b, off)
}

// archive/zip can allocate for the declared count and walk past it before
// returning. Check the actual record boundaries first, skipping variable
// names, comments and extras without interpreting them.
func openArchive(ctx context.Context, f io.ReaderAt, size int64) (*zip.Reader, error) {
	r := &archiveInput{ctx, f, 3 << 20} // 12 records with three 64 KiB fields each, plus bookkeeping.
	tail := make([]byte, min(size, 1024))
	if _, err := r.ReadAt(tail, size-int64(len(tail))); err != nil {
		return nil, err
	}
	le := binary.LittleEndian
	i := directoryEnd(tail)
	if i < 0 && size > int64(len(tail)) {
		tail = make([]byte, min(size, 65535+22))
		if _, err := r.ReadAt(tail, size-int64(len(tail))); err != nil {
			return nil, err
		}
		i = directoryEnd(tail)
	}
	if i < 0 {
		return nil, zip.ErrFormat
	}
	end := size - int64(len(tail)-i)
	count := uint64(le.Uint16(tail[i+10:]))
	length := uint64(le.Uint32(tail[i+12:]))
	offset := uint64(le.Uint32(tail[i+16:]))
	if count == 65535 || length == 0xffffffff || offset == 0xffffffff {
		var loc [20]byte
		var hdr [56]byte
		if _, e := r.ReadAt(loc[:], end-20); e != nil || le.Uint32(loc[:]) != 0x07064b50 {
			return nil, zip.ErrFormat
		}
		end = int64(le.Uint64(loc[8:]))
		if _, e := r.ReadAt(hdr[:], end); e != nil || le.Uint32(hdr[:]) != 0x06064b50 {
			return nil, zip.ErrFormat
		}
		count, length, offset = le.Uint64(hdr[32:]), le.Uint64(hdr[40:]), le.Uint64(hdr[48:])
	}
	if count > maxEntries || offset > uint64(end) || length != uint64(end)-offset {
		return nil, zip.ErrFormat
	}
	var h [46]byte
	for n := uint64(0); n < count; n++ {
		if _, e := r.ReadAt(h[:], int64(offset)); e != nil || le.Uint32(h[:]) != 0x02014b50 {
			return nil, zip.ErrFormat
		}
		offset += 46 + uint64(le.Uint16(h[28:])) + uint64(le.Uint16(h[30:])) + uint64(le.Uint16(h[32:]))
	}
	if offset != uint64(end) {
		return nil, zip.ErrFormat
	}
	z, err := zip.NewReader(r, size)
	r.remaining = -1
	return z, err
}

func directoryEnd(tail []byte) int {
	if len(tail) < 22 {
		return -1
	}
	i := bytes.LastIndex(tail[:len(tail)-18], []byte("PK\x05\x06"))
	if i < 0 || int(binary.LittleEndian.Uint16(tail[i+20:])) != len(tail)-i-22 {
		return -1
	}
	return i
}
