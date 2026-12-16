import { createContext, useCallback, useContext, useEffect, useState } from "react";
import api, { extractErrorMessage } from "../services/api";
import { useAuth } from "./AuthContext";

const ChatContext = createContext(null);

const GUEST_STORAGE_KEY = "medicare_guest_chat";

const WELCOME_MESSAGES = {
  Auto:
    "Hey! I am your MediCare AI Assistant. Chat with me in English, हिंदी, Hinglish, or any language—I will reply in your language and recommend verified specialists.",
  English:
    "Hello! I am the MediCare AI Triage Assistant. Describe your symptoms or click a body part on the Home page, and I will ask a few clarifying questions and recommend verified specialists.",
  Hindi:
    "नमस्ते! मैं MediCare AI ट्राइएज असिस्टेंट हूँ। कृपया अपने लक्षण बताएं, मैं कुछ प्रश्न पूछकर आपको उपयुक्त विशेषज्ञ डॉक्टर सुझाऊंगी।",
  Hinglish:
    "Namaste! Main MediCare AI Triage Assistant hoon. Apne symptoms batayein, main kuch sawal pooch kar aapko sahi specialist doctor suggest karungi.",
};

function createWelcomeMessage(language) {
  return {
    id: `welcome-${language}`,
    role: "assistant",
    content: WELCOME_MESSAGES[language] || WELCOME_MESSAGES.Auto,
    language,
    suggested_specialties: [],
    urgency: "low",
    suggested_doctors: [],
    created_at: new Date().toISOString(),
  };
}

export function ChatProvider({ children }) {
  const { user } = useAuth();
  const [language, setLanguage] = useState("Auto");
  const [sessionId, setSessionId] = useState(null);
  // Proves this browser owns a guest (logged-out) session; the server returns it with every reply.
  const [sessionToken, setSessionToken] = useState(null);
  const [messages, setMessages] = useState([createWelcomeMessage("Auto")]);
  const [sending, setSending] = useState(false);
  const [prefilledPrompt, setPrefilledPrompt] = useState("");
  const [widgetOpen, setWidgetOpen] = useState(false);
  const [hasEmergency, setHasEmergency] = useState(false);

  // Restore guest chat from sessionStorage when unauthenticated
  useEffect(() => {
    if (!user) {
      try {
        const saved = sessionStorage.getItem(GUEST_STORAGE_KEY);
        if (saved) {
          const parsed = JSON.parse(saved);
          if (Array.isArray(parsed.messages) && parsed.messages.length > 0) {
            setMessages(parsed.messages);
            setSessionId(parsed.sessionId || null);
            setSessionToken(parsed.sessionToken || null);
            setLanguage(parsed.language || "Auto");
            setHasEmergency(Boolean(parsed.hasEmergency));
          }
        }
      } catch {
        // Ignore malformed sessionStorage
      }
    }
  }, [user]);

  // Save guest chat to sessionStorage
  useEffect(() => {
    if (!user) {
      try {
        sessionStorage.setItem(
          GUEST_STORAGE_KEY,
          JSON.stringify({ sessionId, sessionToken, language, messages, hasEmergency })
        );
      } catch {
        // Ignore storage quota errors
      }
    }
  }, [user, sessionId, sessionToken, language, messages, hasEmergency]);

  const changeLanguage = useCallback((nextLang) => {
    setLanguage(nextLang);
    setMessages((prev) => {
      if (prev.length === 1 && String(prev[0].id).startsWith("welcome-")) {
        return [createWelcomeMessage(nextLang)];
      }
      return prev;
    });
  }, []);

  const startNewChat = useCallback(() => {
    setSessionId(null);
    setSessionToken(null);
    setHasEmergency(false);
    setMessages([createWelcomeMessage(language)]);
    if (!user) {
      sessionStorage.removeItem(GUEST_STORAGE_KEY);
    }
  }, [language, user]);

  const loadSession = useCallback(async (targetSessionId) => {
    const res = await api.get(`/api/chat/sessions/${targetSessionId}`);
    const data = res.data;
    setSessionId(data.id);
    setSessionToken(null);
    setLanguage(data.language || "Auto");
    const mapped = data.messages.map((m) => ({
      ...m,
      suggested_doctors: [],
    }));
    setMessages(mapped.length > 0 ? mapped : [createWelcomeMessage(data.language || "Auto")]);
    setHasEmergency(mapped.some((m) => m.urgency === "high"));
  }, []);

  const sendMessage = useCallback(
    async (text) => {
      const trimmed = text.trim();
      if (!trimmed || sending) return null;

      const tempUserMsg = {
        id: `user-${Date.now()}`,
        role: "user",
        content: trimmed,
        language,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, tempUserMsg]);
      setSending(true);

      try {
        const res = await api.post("/api/chat/message", {
          message: trimmed,
          language,
          session_id: sessionId,
          session_token: sessionToken,
        });
        const data = res.data;
        setSessionId(data.session_id);
        setSessionToken(data.session_token || null);
        if (data.urgency === "high") {
          setHasEmergency(true);
        }

        const assistantMsg = {
          id: data.message_id,
          role: "assistant",
          content: data.reply,
          language: data.language,
          suggested_specialties: data.suggested_specialties || [],
          urgency: data.urgency || "low",
          suggested_doctors: data.suggested_doctors || [],
          sources: data.sources || [],
          created_at: data.created_at,
        };
        setMessages((prev) => [...prev, assistantMsg]);
        return assistantMsg;
      } catch (err) {
        const errMsg = extractErrorMessage(err, "Unable to reach AI triage service.");
        setMessages((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            role: "assistant",
            content: `Sorry, there was an error processing your request: ${errMsg}`,
            language,
            suggested_specialties: [],
            urgency: "low",
            suggested_doctors: [],
            created_at: new Date().toISOString(),
          },
        ]);
        return null;
      } finally {
        setSending(false);
      }
    },
    [language, sending, sessionId, sessionToken]
  );

  return (
    <ChatContext.Provider
      value={{
        language,
        changeLanguage,
        sessionId,
        messages,
        sending,
        prefilledPrompt,
        setPrefilledPrompt,
        widgetOpen,
        setWidgetOpen,
        hasEmergency,
        sendMessage,
        startNewChat,
        loadSession,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}

export function useChat() {
  const ctx = useContext(ChatContext);
  if (!ctx) {
    throw new Error("useChat must be used within ChatProvider");
  }
  return ctx;
}
