import axios from 'axios';

const api = axios.create({
  baseURL: 'http://localhost:8000',
});

// The backend uses a simple X-Username header for role-based auth.
// We store the current username in localStorage and attach it to every request.

export const setRole = (username, role) => {
    localStorage.setItem('user', JSON.stringify({ username, role }));
};

export const getRole = () => {
    const user = localStorage.getItem('user');
    return user ? JSON.parse(user) : { username: 'e2e_lawyer', role: 'lawyer' };
};

// Automatically attach the X-Username header to every outgoing request
api.interceptors.request.use((config) => {
    const { username } = getRole();
    config.headers['X-Username'] = username;
    return config;
});

export default api;
