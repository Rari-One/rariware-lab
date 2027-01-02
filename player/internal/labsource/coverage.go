package labsource

// One lane owns a single row. Each pixel enters touched at most once per stamp.
type coverage struct {
	bits    []byte
	touched []uint16
}

func over(dst *rgb, col rgb, a byte) {
	for i, v := range col {
		dst[i] = byte((int(a)*int(v) + int(255-a)*int(dst[i]) + 127) / 255)
	}
}
func (j *job) put(line []pixel, x, i int64, m *coverage) {
	if j.alpha == 255 {
		line[x][i] = j.col
		return
	}
	if j.group == 0 {
		over(&line[x][i], j.col, j.alpha)
		return
	}
	if m.bits[x] == 0 {
		m.touched = append(m.touched, uint16(x))
	}
	m.bits[x] |= 1 << i
}

func (m *coverage) flush(line []pixel, c rgb, a byte) {
	for _, x := range m.touched {
		for i := range 4 {
			if m.bits[x]&(1<<i) != 0 {
				over(&line[x][i], c, a)
			}
		}
		m.bits[x] = 0
	}
	m.touched = m.touched[:0]
}
