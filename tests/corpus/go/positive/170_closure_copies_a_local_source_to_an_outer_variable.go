package p

// EXPECT: 1
import "log"

func audit(password string) {
    value := "ok"
    func() {
        temp := password
        value = temp
    }()
    log.Print(value)
}
