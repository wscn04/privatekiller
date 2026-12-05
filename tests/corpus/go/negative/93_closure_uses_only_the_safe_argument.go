package p

// EXPECT: 0
import "log"

func audit(password string) {
    value := "ok"
    func(x, y string) { value = x; _ = y }("ok", password)
    log.Print(value)
}
