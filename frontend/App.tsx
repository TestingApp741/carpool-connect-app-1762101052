import React, { useEffect, useState, useCallback, useMemo, createContext, useContext } from 'react';
import {
  SafeAreaView,
  StyleSheet,
  View,
  ActivityIndicator,
  Alert,
  Platform,
  KeyboardAvoidingView,
} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { NavigationContainer, DefaultTheme, DarkTheme } from '@react-navigation/native';
import { createStackNavigator, StackNavigationOptions } from '@react-navigation/stack';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import Icon from 'react-native-vector-icons/Ionicons';
import * as Notifications from 'expo-notifications';
import * as Location from 'expo-location';

import RegistrationScreen from './screens/RegistrationScreen';
import LoginScreen from './screens/LoginScreen';
import RideSearchScreen from './screens/RideSearchScreen';
import RideCreateScreen from './screens/RideCreateScreen';
import RideDetailScreen from './screens/RideDetailScreen';
import RealTimeTrackingScreen from './screens/RealTimeTrackingScreen';
import MessagingScreen from './screens/MessagingScreen';
import ProfileScreen from './screens/ProfileScreen';
import AdminDashboardScreen from './screens/AdminDashboardScreen';

import { apiClient, setAuthToken, clearAuthToken } from './services/apiClient';
import { User, Ride, Message } from './types';

type AuthContextType = {
  user: User | null;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  signUp: (data: { email: string; password: string; name: string }) => Promise<void>;
  loading: boolean;
};

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const Stack = createStackNavigator();
const Tab = createBottomTabNavigator();

const AuthProvider: React.FC = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const loadUserFromStorage = useCallback(async () => {
    try {
      const token = await AsyncStorage.getItem('authToken');
      if (token) {
        setAuthToken(token);
        const response = await apiClient.get<User>('/auth/me');
        setUser(response.data);
      }
    } catch (error) {
      console.warn('Failed to load user from storage', error);
      setUser(null);
      clearAuthToken();
      await AsyncStorage.removeItem('authToken');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUserFromStorage();
  }, [loadUserFromStorage]);

  const signIn = useCallback(async (email: string, password: string) => {
    setLoading(true);
    try {
      const response = await apiClient.post<{ token: string; user: User }>('/auth/login', {
        email,
        password,
      });
      const { token, user } = response.data;
      await AsyncStorage.setItem('authToken', token);
      setAuthToken(token);
      setUser(user);
    } catch (error: any) {
      Alert.alert('Login Failed', error?.response?.data?.message || 'Unknown error');
      throw error;
    } finally {
      setLoading(false);
    }
  }, []);

  const signOut = useCallback(async () => {
    setLoading(true);
    try {
      await AsyncStorage.removeItem('authToken');
      clearAuthToken();
      setUser(null);
    } catch (error) {
      console.warn('Error signing out', error);
    } finally {
      setLoading(false);
    }
  }, []);

  const signUp = useCallback(
    async (data: { email: string; password: string; name: string }) => {
      setLoading(true);
      try {
        const response = await apiClient.post<{ token: string; user: User }>('/auth/register', data);
        const { token, user } = response.data;
        await AsyncStorage.setItem('authToken', token);
        setAuthToken(token);
        setUser(user);
      } catch (error: any) {
        Alert.alert('Registration Failed', error?.response?.data?.message || 'Unknown error');
        throw error;
      } finally {
        setLoading(false);
      }
    },
    []
  );

  const value = useMemo(
    () => ({
      user,
      signIn,
      signOut,
      signUp,
      loading,
    }),
    [user, signIn, signOut, signUp, loading]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

const AuthStack = () => (
  <Stack.Navigator
    screenOptions={{
      headerShown: false,
    }}
  >
    <Stack.Screen name="Login" component={LoginScreen} />
    <Stack.Screen name="Registration" component={RegistrationScreen} />
  </Stack.Navigator>
);

const RideStack = () => (
  <Stack.Navigator>
    <Stack.Screen name="RideSearch" component={RideSearchScreen} options={{ title: 'Search Rides' }} />
    <Stack.Screen name="RideCreate" component={RideCreateScreen} options={{ title: 'Create Ride' }} />
    <Stack.Screen name="RideDetail" component={RideDetailScreen} options={{ title: 'Ride Details' }} />
    <Stack.Screen
      name="RealTimeTracking"
      component={RealTimeTrackingScreen}
      options={{ title: 'Live Tracking' }}
    />
  </Stack.Navigator>
);

const MessagingStack = () => (
  <Stack.Navigator>
    <Stack.Screen name="Messaging" component={MessagingScreen} options={{ title: 'Messages' }} />
  </Stack.Navigator>
);

const ProfileStack = () => (
  <Stack.Navigator>
    <Stack.Screen name="Profile" component={ProfileScreen} options={{ title: 'Profile' }} />
  </Stack.Navigator>
);

const AdminStack = () => (
  <Stack.Navigator>
    <Stack.Screen name="AdminDashboard" component={AdminDashboardScreen} options={{ title: 'Admin Dashboard' }} />
  </Stack.Navigator>
);

const MainTabs = () => {
  const { user } = useAuth();

  return (
    <Tab.Navigator
      screenOptions={({ route }) => ({
        tabBarIcon: ({ color, size }) => {
          let iconName = 'ios-home';
          if (route.name === 'Rides') {
            iconName = 'ios-car';
          } else if (route.name === 'Messages') {
            iconName = 'ios-chatbubbles';
          } else if (route.name === 'Profile') {
            iconName = 'ios-person';
          } else if (route.name === 'Admin' && user?.isAdmin) {
            iconName = 'ios-settings';
          }
          return <Icon name={iconName} size={size} color={color} />;
        },
        tabBarActiveTintColor: '#2f95dc',
        tabBarInactiveTintColor: 'gray',
        headerShown: false,
      })}
    >
      <Tab.Screen name="Rides" component={RideStack} />
      <Tab.Screen name="Messages" component={MessagingStack} />
      <Tab.Screen name="Profile" component={ProfileStack} />
      {user?.isAdmin && <Tab.Screen name="Admin" component={AdminStack} />}
    </Tab.Navigator>
  );
};

const App = () => {
  const { user, loading } = useAuth();
  const [locationPermissionGranted, setLocationPermissionGranted] = useState(false);

  useEffect(() => {
    const requestLocationPermission = async () => {
      const { status } = await Location.requestForegroundPermissionsAsync();
      setLocationPermissionGranted(status === 'granted');
      if (status !== 'granted') {
        Alert.alert(
          'Location Permission Required',
          'This app requires location permission to provide real-time ride tracking and search features.'
        );
      }
    };
    requestLocationPermission();
  }, []);

  useEffect(() => {
    const subscription = Notifications.addNotificationReceivedListener(notification => {
      // Handle incoming push notifications here if needed
    });
    return () => subscription.remove();
  }, []);

  if (loading) {
    return (
      <SafeAreaView style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#2f95dc" />
      </SafeAreaView>
    );
  }

  return (
    <NavigationContainer theme={Platform.OS === 'ios' ? DefaultTheme : DarkTheme}>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={Platform.OS === 'ios' ? 64 : 0}
      >
        {user ? <MainTabs /> : <AuthStack />}
      </KeyboardAvoidingView>
    </NavigationContainer>
  );
};

const styles = StyleSheet.create({
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },
});

export default () => (
  <AuthProvider>
    <App />
  </AuthProvider>
);