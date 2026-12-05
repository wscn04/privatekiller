package corpus

// EXPECT: 1
// A local type does not replace the fields of the package type of the same name.
import "log"
type Record struct { Password string }
func build() { type Record struct { ID int }; _ = Record{} }
func audit(r Record) {
 log.Printf("record %v", r)
}
