package labsource

import (
	"strings"
	"testing"
)

func TestBudgetReport(t *testing.T) {
	s := strings.Replace(head, "1 frames", "2 frames", 1) + "track x px {\n0 -10\n1 4 hold\n2 4 hold\n}\nlayer a {\n" + strings.Repeat("halo @x 4 4 #FFFFFF\n", 2) + dot + "}\n"
	_, e := Parse(ctx, s)
	if e == nil || e.Error() != "paint budget frame 1 (cumulative) frame work 2576/2560 units fixed 512, largest work [line 12 halo 1024] [line 13 halo 1024]" {
		t.Fatal(e)
	}
	for _, tc := range []struct {
		w, rows int64
		fps     int64
		want    string
	}{
		{82944000, 1000000, 24, ""}, {82944001, 0, 1, "frame work 82944001/82944000"}, {66355201, 0, 30, "rate 1990656030/1990656000"}, {0, 1000001, 1, "rows 1000001/1000000"}, {82944001, 1000001, 30, "rows 1000001/1000000"},
	} {
		func() {
			defer func() {
				v := recover()
				if v == nil && tc.want == "" {
					return
				}
				f, ok := v.(fault)
				if !ok || tc.want == "" || !strings.Contains(f.msg, tc.want) || len(f.msg) > 1024 {
					t.Errorf("%+v: %v", tc, v)
				}
			}()
			frameCost{work: tc.w, rows: tc.rows}.check(0, 2073600, tc.fps)
		}()
	}
}
