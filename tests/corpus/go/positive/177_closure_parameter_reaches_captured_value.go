package p

// EXPECT: 1
import "log"

func audit(password string) {
    value := "ok"
    func(x string) { value = x }(password)
    log.Print(value)
}
