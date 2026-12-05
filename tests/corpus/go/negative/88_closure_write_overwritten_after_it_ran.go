package corpus

// EXPECT: 0
// MR 22 review: the closure runs where it stands; the later assignment overwrites what it wrote.
import "log"

func audit(password string) {
    value := "ok"
    func() { value = password }()
    value = "ok"
    log.Print(value)
}
