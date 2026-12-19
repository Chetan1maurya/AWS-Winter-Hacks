import { useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  FileAudio,
  FileVideo,
  Globe,
  Lock,
  UploadCloud,
  User,
  UtensilsCrossed,
  X,
} from 'lucide-react';
import { useToast } from '../components/useToast';
import { normalizeApiError, uploadCookingRecording } from '../services/api';

const ACCEPTED_EXTENSIONS = ['mp4', 'mov', 'mp3', 'wav'];
const ACCEPTED_MIME_TYPES = [
  'video/mp4',
  'video/quicktime',
  'audio/mpeg',
  'audio/mp3',
  'audio/wav',
  'audio/x-wav',
  'audio/wave',
];
const MAX_FILE_SIZE_BYTES = 500 * 1024 * 1024; // 500 MB

const LANGUAGES = [
  {
    value: 'Hindi',
    label: 'Hindi',
    hint: 'Spoken in Hindi or Hinglish',
  },
  {
    value: 'English',
    label: 'English',
    hint: 'Spoken in English',
  },
  {
    value: 'Automatic',
    label: 'Automatic',
    hint: 'Detect language automatically',
  },
];

function formatFileSize(bytes) {
  if (!bytes) return '0 B';
  const mb = bytes / (1024 * 1024);
  if (mb >= 1) return `${mb.toFixed(1)} MB`;
  return `${Math.round(bytes / 1024)} KB`;
}

export default function UploadPage() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const fileInputRef = useRef(null);

  const [selectedFile, setSelectedFile] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [recipeName, setRecipeName] = useState('');
  const [cookName, setCookName] = useState('');
  const [language, setLanguage] = useState('Automatic');
  const [visibility, setVisibility] = useState('private');

  const [validationError, setValidationError] = useState('');
  const [submitError, setSubmitError] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

  const isAudioFile = useMemo(() => {
    if (!selectedFile) return false;
    const ext = selectedFile.name.split('.').pop()?.toLowerCase();
    return ext === 'mp3' || ext === 'wav' || selectedFile.type.startsWith('audio/');
  }, [selectedFile]);

  const validateFile = (file) => {
    if (!file) return 'Please select a recording file.';
    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    const hasValidExt = ACCEPTED_EXTENSIONS.includes(ext);
    const hasValidMime = !file.type || ACCEPTED_MIME_TYPES.includes(file.type);

    if (!hasValidExt || !hasValidMime) {
      return 'Unsupported file format. Please upload an MP4, MOV, MP3, or WAV file.';
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      return `File is too large (${formatFileSize(file.size)}). Maximum allowed size is 500 MB.`;
    }
    if (file.size === 0) {
      return 'The selected file appears to be empty.';
    }
    return '';
  };

  const handleFileSelection = (file) => {
    const errorMsg = validateFile(file);
    if (errorMsg) {
      setValidationError(errorMsg);
      setSelectedFile(null);
      addToast({
        variant: 'error',
        title: 'Invalid recording file',
        message: errorMsg,
      });
      return;
    }

    setValidationError('');
    setSubmitError('');
    setSelectedFile(file);
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setIsDragging(false);
    if (isUploading) return;
    const droppedFile = event.dataTransfer.files?.[0];
    if (droppedFile) {
      handleFileSelection(droppedFile);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitError('');

    const fileErr = validateFile(selectedFile);
    if (fileErr) {
      setValidationError(fileErr);
      addToast({ variant: 'error', title: 'Recording required', message: fileErr });
      return;
    }

    if (!recipeName.trim()) {
      const msg = 'Please enter a name for this recipe.';
      setValidationError(msg);
      addToast({ variant: 'warning', title: 'Recipe name missing', message: msg });
      return;
    }

    if (!cookName.trim()) {
      const msg = "Please enter the cook's name so we can credit them.";
      setValidationError(msg);
      addToast({ variant: 'warning', title: "Cook's name missing", message: msg });
      return;
    }

    setValidationError('');
    setIsUploading(true);
    setUploadProgress(0);

    try {
      const data = await uploadCookingRecording(
        {
          file: selectedFile,
          recipeName,
          cookName,
          language,
          visibility,
        },
        (percent) => setUploadProgress(percent)
      );

      const createdId = data?.recipe_id || data?.job_id;
      if (!createdId) {
        throw new Error('Server did not return a recipe ID.');
      }

      const localPreviewUrl = URL.createObjectURL(selectedFile);

      addToast({
        variant: 'success',
        title: 'Recording uploaded',
        message: 'Your recipe is now being transcribed and structured.',
      });

      navigate(`/processing/${encodeURIComponent(createdId)}`, {
        state: {
          videoPreviewUrl: localPreviewUrl,
          isAudio: isAudioFile,
          recipeName: recipeName.trim(),
          cookName: cookName.trim(),
          language,
          visibility,
        },
      });
    } catch (error) {
      const readable = normalizeApiError(error);
      setSubmitError(readable);
      addToast({
        variant: 'error',
        title: 'Upload failed',
        message: readable,
      });
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6 lg:px-8 lg:py-16">
      <div className="text-center">
        <span className="text-xs font-semibold tracking-widest text-[#C85328] uppercase">
          Create Recipe
        </span>
        <h1 className="font-editorial mt-2 text-4xl font-bold text-[#2C1B12] sm:text-5xl">
          Preserve a Family Dish
        </h1>
        <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-[#5E4335] sm:text-base">
          Upload a cooking video or voice recording. We’ll extract the ingredients,
          steps, visual cues, and family tips directly from the kitchen moment.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        noValidate
        className="mt-10 space-y-8 rounded-[2rem] border border-[#E6D9C5] bg-[#FFFDF9] p-6 shadow-warm sm:p-10"
      >
        {/* Drag and Drop Zone */}
        <div>
          <label className="block text-sm font-semibold text-[#2C1B12]">
            Cooking Recording
          </label>
          <p className="mt-1 text-xs text-[#8C6F5F]">
            Accepted formats: MP4, MOV, MP3, WAV • Max size: 500 MB
          </p>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              if (!isUploading) setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            onClick={() => !isUploading && fileInputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if ((e.key === 'Enter' || e.key === ' ') && !isUploading) {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
            className={`mt-3 flex cursor-pointer flex-col items-center justify-center rounded-3xl border-2 border-dashed px-6 py-10 text-center transition-all ${
              isDragging
                ? 'border-[#C85328] bg-[#FBECE5]/60'
                : selectedFile
                  ? 'border-[#6B7F66]/60 bg-[#EBF0E8]/45'
                  : 'border-[#E6D9C5] bg-[#FAF5EC]/70 hover:border-[#C85328]/60 hover:bg-[#FAF5EC]'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".mp4,.mov,.mp3,.wav,video/mp4,video/quicktime,audio/mpeg,audio/wav"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) handleFileSelection(file);
              }}
            />

            {!selectedFile ? (
              <>
                <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#FBECE5] text-[#C85328]">
                  <UploadCloud className="h-7 w-7" />
                </span>
                <p className="mt-4 text-sm font-semibold text-[#2C1B12]">
                  Drag &amp; drop your video or audio here
                </p>
                <p className="mt-1 text-xs text-[#5E4335]">
                  or{' '}
                  <span className="font-semibold text-[#C85328] underline underline-offset-2">
                    browse your device
                  </span>
                </p>
              </>
            ) : (
              <div className="flex w-full max-w-md items-center justify-between gap-4 rounded-2xl border border-[#E6D9C5] bg-[#FFFDF9] p-4 text-left shadow-xs">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#EBF0E8] text-[#4F614B]">
                    {isAudioFile ? (
                      <FileAudio className="h-5 w-5" />
                    ) : (
                      <FileVideo className="h-5 w-5" />
                    )}
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-[#2C1B12]">
                      {selectedFile.name}
                    </p>
                    <p className="mt-0.5 flex items-center gap-1.5 text-xs text-[#5E4335]">
                      <CheckCircle2 className="h-3.5 w-3.5 text-[#6B7F66]" />
                      {formatFileSize(selectedFile.size)} • Ready to upload
                    </p>
                  </div>
                </div>

                {!isUploading && (
                  <button
                    type="button"
                    aria-label="Remove selected file"
                    onClick={(e) => {
                      e.stopPropagation();
                      setSelectedFile(null);
                      if (fileInputRef.current) fileInputRef.current.value = '';
                    }}
                    className="rounded-lg p-1.5 text-[#8C6F5F] transition-colors hover:bg-[#F3EAD8] hover:text-[#2C1B12]"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Recipe & Cook Details */}
        <div className="grid gap-6 sm:grid-cols-2">
          <div>
            <label
              htmlFor="recipe-name"
              className="flex items-center gap-2 text-sm font-semibold text-[#2C1B12]"
            >
              <UtensilsCrossed className="h-4 w-4 text-[#C85328]" />
              Recipe Name
            </label>
            <input
              id="recipe-name"
              type="text"
              required
              disabled={isUploading}
              value={recipeName}
              onChange={(e) => setRecipeName(e.target.value)}
              placeholder="e.g., Nani’s Dal Makhani"
              className="mt-2 w-full rounded-2xl border border-[#E6D9C5] bg-[#FAF5EC]/60 px-4 py-3 text-sm text-[#2C1B12] placeholder-[#8C6F5F] transition-colors focus:border-[#C85328] focus:bg-[#FFFDF9] focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="cook-name"
              className="flex items-center gap-2 text-sm font-semibold text-[#2C1B12]"
            >
              <User className="h-4 w-4 text-[#C85328]" />
              Cook’s Name
            </label>
            <input
              id="cook-name"
              type="text"
              required
              disabled={isUploading}
              value={cookName}
              onChange={(e) => setCookName(e.target.value)}
              placeholder="e.g., Harpreet Kaur (Nani)"
              className="mt-2 w-full rounded-2xl border border-[#E6D9C5] bg-[#FAF5EC]/60 px-4 py-3 text-sm text-[#2C1B12] placeholder-[#8C6F5F] transition-colors focus:border-[#C85328] focus:bg-[#FFFDF9] focus:outline-none"
            />
          </div>
        </div>

        {/* Language Selection */}
        <div>
          <label className="flex items-center gap-2 text-sm font-semibold text-[#2C1B12]">
            <Globe className="h-4 w-4 text-[#6B7F66]" />
            Spoken Language
          </label>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            {LANGUAGES.map((item) => {
              const active = language === item.value;
              return (
                <button
                  key={item.value}
                  type="button"
                  disabled={isUploading}
                  onClick={() => setLanguage(item.value)}
                  className={`flex flex-col items-start rounded-2xl border p-4 text-left transition-all ${
                    active
                      ? 'border-[#C85328] bg-[#FBECE5]/65 shadow-xs'
                      : 'border-[#E6D9C5] bg-[#FAF5EC]/50 hover:border-[#C85328]/40 hover:bg-[#FAF5EC]'
                  }`}
                >
                  <span className="text-sm font-semibold text-[#2C1B12]">
                    {item.label}
                  </span>
                  <span className="mt-1 text-xs text-[#5E4335]">{item.hint}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Recipe Visibility Selector */}
        <div>
          <label className="flex items-center gap-2 text-sm font-semibold text-[#2C1B12]">
            <Lock className="h-4 w-4 text-[#C85328]" />
            Recipe Visibility
          </label>
          <p className="mt-1 text-xs text-[#8C6F5F]">
            You can change visibility at any time from My Recipes or the recipe page.
          </p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <button
              type="button"
              disabled={isUploading}
              onClick={() => setVisibility('private')}
              className={`flex flex-col items-start rounded-2xl border p-4 text-left transition-all ${
                visibility === 'private'
                  ? 'border-[#C85328] bg-[#FBECE5]/65 shadow-xs'
                  : 'border-[#E6D9C5] bg-[#FAF5EC]/50 hover:border-[#C85328]/40 hover:bg-[#FAF5EC]'
              }`}
            >
              <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#2C1B12]">
                <Lock className="h-3.5 w-3.5 text-[#C85328]" />
                Private (Default)
              </span>
              <span className="mt-1 text-xs text-[#5E4335]">
                Only you can access this recipe and its original recording.
              </span>
            </button>

            <button
              type="button"
              disabled={isUploading}
              onClick={() => setVisibility('public')}
              className={`flex flex-col items-start rounded-2xl border p-4 text-left transition-all ${
                visibility === 'public'
                  ? 'border-[#6B7F66] bg-[#EBF0E8]/75 shadow-xs'
                  : 'border-[#E6D9C5] bg-[#FAF5EC]/50 hover:border-[#6B7F66]/45 hover:bg-[#FAF5EC]'
              }`}
            >
              <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#2C1B12]">
                <Globe className="h-3.5 w-3.5 text-[#6B7F66]" />
                Public
              </span>
              <span className="mt-1 text-xs text-[#5E4335]">
                Once approved, other users can discover, watch, and review this recipe.
              </span>
            </button>
          </div>
        </div>

        {/* Validation / Server Error */}
        {(validationError || submitError) && (
          <div
            role="alert"
            className="flex items-start gap-3 rounded-2xl border border-[#C85328]/40 bg-[#FBECE5]/75 p-4 text-sm text-[#2C1B12]"
          >
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-[#C85328]" />
            <p className="leading-relaxed">{validationError || submitError}</p>
          </div>
        )}

        {/* Upload Progress */}
        {isUploading && (
          <div className="rounded-2xl border border-[#E6D9C5] bg-[#FAF5EC] p-4">
            <div className="flex items-center justify-between text-xs font-semibold text-[#2C1B12]">
              <span>Uploading recording to Andaaz Se…</span>
              <span>{uploadProgress}%</span>
            </div>
            <div className="mt-2.5 h-2.5 w-full overflow-hidden rounded-full bg-[#E6D9C5]">
              <div
                className="h-full rounded-full bg-[#C85328] transition-all duration-300"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        <div className="flex items-center justify-end pt-2">
          <button
            type="submit"
            disabled={isUploading}
            className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#C85328] px-8 py-4 text-sm font-semibold text-[#FAF5EC] shadow-warm transition-all hover:bg-[#AD421B] disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto"
          >
            <UploadCloud className="h-4 w-4" />
            {isUploading ? `Uploading (${uploadProgress}%)…` : 'Start Preserving Recipe'}
          </button>
        </div>
      </form>
    </div>
  );
}
