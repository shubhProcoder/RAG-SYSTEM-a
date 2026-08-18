import { useState } from 'react';
import * as apiClient from '../lib/api/client';
import type { ChatMessage, ChatMode, ChatResponse } from '../lib/types/api';

export type ExtendedChatMessage = ChatMessage & {
  responseDetails?: ChatResponse;
};

export function useChat() {
  const [messages, setMessages] = useState<ExtendedChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const sendMessage = async (query: string, mode: ChatMode = "User") => {
    if (!query.trim()) return;

    const userMessage: ExtendedChatMessage = { role: 'user', content: query };
    
    // Add user message to UI immediately
    setMessages((prev) => [...prev, userMessage]);
    setIsLoading(true);
    setError(null);

    try {
      // Send only valid ChatMessage shape to API (exclude responseDetails)
      const chatHistory = messages.map(({ role, content }) => ({ role, content }));
      
      const response = await apiClient.chat({
        query,
        mode,
        chat_history: chatHistory
      });

      const assistantMessage: ExtendedChatMessage = {
        role: 'assistant',
        content: response.answer,
        responseDetails: response,
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err: any) {
      setError(err.message || "Failed to send message");
    } finally {
      setIsLoading(false);
    }
  };

  const clearChat = () => {
    setMessages([]);
    setError(null);
  };

  return {
    messages,
    loading: isLoading,
    isLoading,
    error,
    sendMessage,
    clearChat,
    clearHistory: clearChat
  };
}
