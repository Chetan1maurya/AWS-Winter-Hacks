import { useCallback, useEffect, useState } from 'react';
import { setAuthToken } from '../services/api';
import {
  isFirebaseConfigured,
  signInWithGoogle as firebaseSignInWithGoogle,
  signOutUser,
  subscribeToAuthChanges,
} from '../services/firebase';
import { AuthContext } from './useAuth';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(isFirebaseConfigured);

  useEffect(() => {
    const unsubscribe = subscribeToAuthChanges(async (firebaseUser) => {
      if (firebaseUser) {
        try {
          const token = await firebaseUser.getIdToken();
          setAuthToken(token);
        } catch {
          setAuthToken('');
        }
        setUser({
          uid: firebaseUser.uid,
          email: firebaseUser.email,
          displayName: firebaseUser.displayName,
          photoURL: firebaseUser.photoURL,
        });
      } else {
        setAuthToken('');
        setUser(null);
      }
      setLoading(false);
    });

    return () => unsubscribe();
  }, []);

  const signInWithGoogle = useCallback(async () => {
    const { user: signedInUser, idToken } = await firebaseSignInWithGoogle();
    setAuthToken(idToken);
    setUser({
      uid: signedInUser.uid,
      email: signedInUser.email,
      displayName: signedInUser.displayName,
      photoURL: signedInUser.photoURL,
    });
    return signedInUser;
  }, []);

  const logout = useCallback(async () => {
    await signOutUser();
    setAuthToken('');
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isConfigured: isFirebaseConfigured,
        signInWithGoogle,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
