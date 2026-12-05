package p

// EXPECT: 0
import "log"

func audit(password string, skip bool) {
    value := password
    func() {
        if skip {
            value = "ok"
            return
        }
        value = "ok"
    }()
    log.Print(value)
}
