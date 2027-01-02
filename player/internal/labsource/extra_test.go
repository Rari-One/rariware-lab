package labsource

import (
	"bytes"
	"fmt"
	"math/rand"
	"testing"
)

func TestTriangles(t *testing.T) {
	r := rand.New(rand.NewSource(151))
	count := 0
	for range 1200 {
		a := func() float64 { return float64(r.Intn(80)-24) / 4 }
		p, e := Parse(ctx, scene(fmt.Sprintf("triangle %.2f %.2f %.2f %.2f %.2f %.2f #FFFFFF\n", a(), a(), a(), a(), a(), a())))
		if e != nil {
			continue
		}
		count++
		if !bytes.Equal(render(t, p, 0), oracle(p, 0)) {
			t.Fatal(p.list[0])
		}
	}
	if count < 1100 {
		t.Fatal(count)
	}
	t.Log("triangles", count)
}
