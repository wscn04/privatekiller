package p

// EXPECT: 1
import "log"

func audit(password string, skip bool) {
    value := password
    func() {
        if skip {
            return
        }
        func() { value = "ok" }()
    }()
    log.Print(value)
}
