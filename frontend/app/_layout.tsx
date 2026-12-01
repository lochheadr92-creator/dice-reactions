import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useFonts } from "expo-font";
import { EBGaramond_400Regular, EBGaramond_500Medium, EBGaramond_600SemiBold, EBGaramond_400Regular_Italic } from "@expo-google-fonts/eb-garamond";
import { CormorantGaramond_400Regular, CormorantGaramond_500Medium, CormorantGaramond_600SemiBold, CormorantGaramond_700Bold } from "@expo-google-fonts/cormorant-garamond";
import { JetBrainsMono_400Regular, JetBrainsMono_500Medium, JetBrainsMono_700Bold } from "@expo-google-fonts/jetbrains-mono";
import { useState } from "react";
import { View, ActivityIndicator, Button, StyleSheet, Text, TextInput } from "react-native";
import { hasSecureTestBackend, privateTestEnabled, unlockPrivateTest } from "../src/private-test-access";
import { SafeAreaProvider } from "react-native-safe-area-context";

export default function RootLayout() {
  const [needsUnlock, setNeedsUnlock] = useState(privateTestEnabled);
  const [accessCode, setAccessCode] = useState("");
  const [checking, setChecking] = useState(false);
  const [unlockError, setUnlockError] = useState("");

  async function unlock() {
    if (checking || !accessCode.trim() || !hasSecureTestBackend) return;
    setChecking(true);
    setUnlockError("");
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 90_000);
    try {
      const result = await unlockPrivateTest(accessCode, controller.signal);
      if (result === "ok") {
        setAccessCode("");
        setNeedsUnlock(false);
      } else {
        setUnlockError(result === "invalid" ? "That access code didn’t match." : "Can’t reach the test server. Check your connection and try again.");
      }
    } finally {
      clearTimeout(timer);
      setChecking(false);
    }
  }

  const [loaded] = useFonts({
    EBGaramond_400Regular,
    EBGaramond_500Medium,
    EBGaramond_600SemiBold,
    EBGaramond_400Regular_Italic,
    CormorantGaramond_400Regular,
    CormorantGaramond_500Medium,
    CormorantGaramond_600SemiBold,
    CormorantGaramond_700Bold,
    JetBrainsMono_400Regular,
    JetBrainsMono_500Medium,
    JetBrainsMono_700Bold,
  });

  if (!loaded) {
    return (
      <View style={styles.loading} testID="font-loading-screen">
        <ActivityIndicator size="small" color="#F59E0B" />
      </View>
    );
  }

  if (needsUnlock) {
    return (
      <View style={styles.gate}>
        <Text style={styles.gateTitle}>Statebound Test</Text>
        {hasSecureTestBackend ? (
          <>
            <Text style={styles.gateText}>Enter your private test access code.</Text>
            <TextInput
              accessibilityLabel="Test access code"
              autoCapitalize="none"
              autoCorrect={false}
              editable={!checking}
              maxLength={128}
              onChangeText={setAccessCode}
              onSubmitEditing={unlock}
              secureTextEntry
              style={styles.gateInput}
              value={accessCode}
            />
            <Button title={checking ? "Connecting…" : "Unlock"} disabled={checking || !accessCode.trim()} onPress={unlock} />
            {unlockError ? <Text accessibilityRole="alert" style={styles.gateText}>{unlockError}</Text> : null}
          </>
        ) : <Text style={styles.gateText}>This test build has no secure server configured.</Text>}
      </View>
    );
  }

  return (
    <SafeAreaProvider>
      <StatusBar style="light" />
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: "#050505" },
          animation: "fade",
        }}
      />
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  gate: { flex: 1, justifyContent: "center", padding: 28, gap: 14, backgroundColor: "#050505" },
  gateTitle: { color: "#F3F4F6", fontSize: 26 },
  gateText: { color: "#F3F4F6", fontSize: 16 },
  gateInput: { backgroundColor: "#202024", color: "#F3F4F6", borderRadius: 6, padding: 12 },
  loading: {
    flex: 1,
    backgroundColor: "#050505",
    alignItems: "center",
    justifyContent: "center",
  },
});
