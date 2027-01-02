package labsource

import (
	"context"
	"fmt"
	"math/bits"
	"runtime"
	"sync"
)

type pixel [4]rgb
type job struct {
	alpha byte
	group int
	prim
	box
}

func root(v int64) int64 {
	if v < 2 {
		return v
	}
	x := int64(1) << ((bits.Len64(uint64(v)) + 1) / 2)
	for {
		y := (x + v/x) / 2
		if y >= x {
			return x
		}
		x = y
	}
}

// Solve the three edge inequalities at each sample offset for integer x.
func floor(a, b int64) int64 {
	q := a / b
	if a%b < 0 {
		q--
	}
	return q
}

func (j job) triangle(line []pixel, y int64, mask *coverage) {
	v := [4]point{j.a, j.b, j.c, j.a}
	for i := int64(0); i < 4; i++ {
		lo, hi := j.x, j.u
		for k := 0; k < 3; k++ {
			a, b := v[k], v[k+1]
			dx, dy := b.x-a.x, b.y-a.y
			t := dx*(y*256+64+i/2*128-a.y) - dy*(64+i%2*128-a.x)
			if dy > 0 || dy == 0 && dx < 0 {
				t--
			}
			if dy > 0 {
				hi = min(hi, floor(t, 256*dy)+1)
			} else if dy < 0 {
				lo = max(lo, -floor(t, -256*dy))
			} else if t < 0 {
				hi = lo
				break
			}
		}
		for x := lo; x < hi; x++ {
			j.put(line, x, i, mask)
		}
	}
}

func (j job) row(line []pixel, y int64, mask *coverage) {
	if j.k == "triangle" {
		j.triangle(line, y, mask)
		return
	}
	for x := j.x; x < j.u; x++ {
		dst := &line[x]
		if j.k == "halo" {
			dx, dy := x*256+128-j.a.x, y*256+128-j.a.y
			rem := j.b.x - root(dx*dx+dy*dy)
			if rem <= 0 {
				continue
			}
			for c, v := range j.col {
				a := (int64(v)*rem + j.b.x/2) / j.b.x
				if j.alpha < 255 {
					a = (a*int64(j.alpha) + 127) / 255
				}
				for i := range dst {
					dst[i][c] = byte(min(255, int64(dst[i][c])+a))
				}
			}
			continue
		}
		if j.alpha == 255 && j.k == "rect" && x*256 >= j.a.x && x*256+256 <= j.a.x+j.b.x && y*256 >= j.a.y && y*256+256 <= j.a.y+j.b.y {
			*dst = pixel{j.col, j.col, j.col, j.col}
			continue
		}
		for i := int64(0); i < 4; i++ {
			q := point{x*256 + 64 + i%2*128, y*256 + 64 + i/2*128}
			dx, dy := q.x-j.a.x, q.y-j.a.y
			var hit bool
			switch j.k {
			case "rect":
				hit = dx >= 0 && dx < j.b.x && dy >= 0 && dy < j.b.y
			case "disc":
				hit = dx*dx+dy*dy <= j.b.x*j.b.x
			}
			if hit {
				j.put(line, x, i, mask)
			}
		}
	}
}

// Limit concurrent active and staging paints together. Each lane owns separate rows.
var lanes = make(chan struct{}, 3)

// Width alone says little about paint time. Scratch stays inside the lane
// reservation: at most 1920 pixels × 15 bytes × 3 concurrent rows.
func rowWorkers(w, h, procs int) int {
	if w*h < 100000 {
		return 1
	}
	return min(cap(lanes), procs, h)
}

// Paint writes a complete opaque RGBA frame. Discard the buffer on error.
// Append by draw order to each covered row. Two passes give exact row inventory.
func (p *Plan) Paint(ctx context.Context, n int, out []byte) error {
	if len(out) != 4*p.w*p.h {
		return fmt.Errorf("wrong RGBA buffer length")
	}
	if n < 0 {
		return fmt.Errorf("negative frame")
	}
	n %= p.n
	var mat matrix
	jobs := make([]job, 0, len(p.list))
	index := make([]int, p.h+1)
	for i, d := range p.list {
		if i%64 == 0 && ctx.Err() != nil {
			return ctx.Err()
		}
		g, b := d.at(n, &mat)
		b = b.clip(p)
		if b.x >= b.u || b.y >= b.v {
			continue
		}
		if g.k == "triangle" && cross(g.a, g.b, g.c) < 0 {
			g.b, g.c = g.c, g.b
		}
		a := d.alpha
		if d.tint != nil {
			g.col = unpack(d.tint[n])
		}
		if d.opacity != nil {
			a = byte(d.opacity[n])
		}
		group := 0
		if d.stamp && a < 255 {
			group = d.line*32 + d.copyIndex
		}
		jobs = append(jobs, job{a, group, g, b})
		for y := b.y; y < b.v; y++ {
			index[y+1]++
		}
	}
	for i := 1; i <= p.h; i++ {
		index[i] += index[i-1]
	}
	pos := append([]int(nil), index...)
	ids := make([]uint16, index[p.h])
	for i, j := range jobs {
		if i%64 == 0 && ctx.Err() != nil {
			return ctx.Err()
		}
		for y := j.y; y < j.v; y++ {
			ids[pos[y]] = uint16(i)
			pos[y]++
		}
	}
	workers := rowWorkers(p.w, p.h, runtime.GOMAXPROCS(0))

	var wg sync.WaitGroup
	for lane := 0; lane < workers; lane++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			select {
			case lanes <- struct{}{}:
				defer func() { <-lanes }()
			case <-ctx.Done():
				return
			}
			line := make([]pixel, p.w)
			var mask coverage
			if p.second {
				mask.bits = make([]byte, p.w)
				mask.touched = make([]uint16, 0, p.w)
			}
			for y := lane; y < p.h; y += workers {
				at := y * p.w * 4
				if ctx.Err() != nil {
					return
				}
				base := p.background(n, y)
				for x := range line {
					line[x] = pixel{base, base, base, base}
				}
				row := ids[index[y]:index[y+1]]
				for i, id := range row {
					if i%64 == 0 && ctx.Err() != nil {
						return
					}
					j := &jobs[id]
					j.row(line, int64(y), &mask)
					// Clipping can remove intervening parts, but each copy's
					// surviving parts remain contiguous in source order.
					if j.group != 0 && (i+1 == len(row) || jobs[row[i+1]].group != j.group) {
						if ctx.Err() != nil {
							return
						}
						mask.flush(line, j.col, j.alpha)
					}
				}
				for x := range line {
					v := &line[x]
					for k := range 3 {
						out[at] = byte((int(v[0][k]) + int(v[1][k]) + int(v[2][k]) + int(v[3][k]) + 2) / 4)
						at++
					}
					out[at] = 255
					at++
				}
			}
		}()
	}
	wg.Wait()
	if ctx.Err() != nil {
		return ctx.Err()
	}
	return nil
}
