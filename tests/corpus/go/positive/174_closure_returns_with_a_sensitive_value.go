package p

// EXPECT: 1
import "log"

func audit(password string, skip bool) {
    value := "ok"
    func() {
        if skip {
            value = password
            return
        }
        value = "ok"
    }()
    log.Print(value)
}
