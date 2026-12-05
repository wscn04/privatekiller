package p

// EXPECT: 1
import "log"

func audit(password string) {
    value := password
    func() {
        defer func() { recover() }()
        panic("stop")
        value = "ok"
    }()
    log.Print(value)
}
