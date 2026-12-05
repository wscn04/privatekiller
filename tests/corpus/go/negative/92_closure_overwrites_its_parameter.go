package p

// EXPECT: 0
import "log"

func audit(password string) {
    value := "ok"
    func(x string) { x = "ok"; value = x }(password)
    log.Print(value)
}
