import React from 'react';
import { Routes, Route } from 'react-router-dom';
import { Box } from '@mui/material';

function App() {
  return (
    <Box sx={{ display: 'flex', height: '100vh' }}>
      <Routes>
        <Route path="/" element={<div>Export Software Suite - Coming Soon</div>} />
      </Routes>
    </Box>
  );
}

export default App;