package p

// EXPECT: 1
import "log"

func audit(password string, skip bool) {
    value := password
    func() {
        if skip {
            value = "ok"
            return
        }
        value := "ok"
        _ = value
        return
    }()
    log.Print(value)
}
