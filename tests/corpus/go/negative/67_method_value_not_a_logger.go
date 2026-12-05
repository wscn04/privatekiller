package corpus

// EXPECT: 0
// A method value of a non-logger: `save := s.Save` stores the password, it does not log it.
type store struct{}

func (s *store) Save(value string) {}

func keep(s *store, password string) {
	save := s.Save
	save(password)
}
