package p

// EXPECT: 1
import "log"

func audit(password string, skip bool) {
    value := password
    func() {
        if skip {
            goto end
        }
        value = "ok"
    end:
        return
    }()
    log.Print(value)
}
