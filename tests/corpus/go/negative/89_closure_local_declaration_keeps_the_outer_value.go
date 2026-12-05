package p

// EXPECT: 0
import "log"

func audit(password string) {
    value := "ok"
    func() {
        value := password
        _ = value
    }()
    log.Print(value)
}
