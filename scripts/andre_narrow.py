class Andre:
  def __init__(self):
    self.name = "Andre Al Farizi Sebayang"
    self.role = "Full Stack Developer"
    self.university = "Universitas Sumatera Utara"
    self.major = "Information Technology"
    self.stack = {
      "languages": [
        "Python", "PHP", "JavaScript",
        "TypeScript", "Dart", "Kotlin",
        "Java", "C++", "C"],
      "web": [
        "Laravel", "React", "Next.js",
        "Express", "Tailwind CSS"],
      "mobile": ["Flutter", "Jetpack Compose"],
      "database": [
        "Supabase", "Neon",
        "PostgreSQL", "MySQL"],
      "data": [
        "pandas", "scikit-learn", "Streamlit"],
    }
    self.interests = [
      "Problem solving",
      "Learning new tech stacks",
      "Building useful things"]
    self.goal = "Become a great software engineer"

  def say_hi(self):
    print(f"Hi, I'm {self.name}. "
          "Let's build something together.")


Andre().say_hi()
