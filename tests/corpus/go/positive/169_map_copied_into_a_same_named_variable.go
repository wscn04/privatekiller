package p

// EXPECT: 1
import "log"

func audit(password string) {
    items := map[string]int{password: 1}
    {
        items := items
        for key := range items {
            log.Print(key)
        }
    }
}
