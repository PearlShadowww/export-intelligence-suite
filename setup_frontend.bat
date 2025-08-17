@echo off
echo Setting up Export Software Suite Frontend...

echo Installing Node.js dependencies...
cd frontend
npm install

echo Frontend setup complete!
echo To start the development server, run: npm run electron-dev