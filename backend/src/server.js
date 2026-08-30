const express = require('express');
const cors = require('cors');
const dotenv = require('dotenv');
const path = require('path');
const fs = require('fs');
const { initializePersistence, getPersistenceState } = require('./services/reportStore');

dotenv.config();

const app = express();

app.use(cors({
  origin: ['https://claimforge-beta.vercel.app', 'http://localhost:5173']
}));
app.use(express.json());

const uploadsDir = path.join(__dirname, '../uploads');
if (!fs.existsSync(uploadsDir)) {
  fs.mkdirSync(uploadsDir);
}

const routes = require('./routes');
app.use('/api', routes);

const PORT = process.env.PORT || 3001;
const MONGODB_URI = process.env.MONGODB_URI;

app.listen(PORT, () => {
  console.log(`Server running on port ${PORT}`);
  console.log('Persistence state:', getPersistenceState());
});

(async () => {
  const persistence = await initializePersistence(MONGODB_URI);
  if (persistence.available) {
    console.log('MongoDB connected');
  } else {
    console.warn(`MongoDB unavailable, running in ${persistence.mode} mode: ${persistence.message}`);
  }
  console.log('Persistence state:', getPersistenceState());
})();
