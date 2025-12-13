import { useEffect } from "react";
import axios from "axios";

function App() {
  useEffect(() => {
    axios.get("/api/")
      .then(res => console.log(res.data))
      .catch(err => console.error(err));
  }, []);

  return <h1>OneTime Frontend is Live 🚀</h1>;
}

export default App;
