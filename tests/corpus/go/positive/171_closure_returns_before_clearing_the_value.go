package p

// EXPECT: 1
import "log"

func audit(password string, skip bool) {
    value := password
    func() {
        if skip {
            return
        }
        value = "ok"
    }()
    log.Print(value)
}
