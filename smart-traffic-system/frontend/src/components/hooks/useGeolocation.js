import { useState } from "react";

export const useGeolocation = () => {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  const getLocation = () => {
    setIsLoading(true);
    setError(null);

    // Trả về một Promise để component có thể .then()
    return new Promise((resolve, reject) => {
      if (!navigator.geolocation) {
        setError("Trình duyệt không hỗ trợ Geolocation");
        setIsLoading(false);
        reject("Trình duyệt không hỗ trợ Geolocation");
        return;
      }

      navigator.geolocation.getCurrentPosition(
        (position) => {
          const pos = [position.coords.latitude, position.coords.longitude];
          setIsLoading(false);
          resolve(pos);
        },
        (err) => {
          setError(err.message);
          setIsLoading(false);
          reject(err.message);
        },
      );
    });
  };

  return { getLocation, isLoading, error };
};
