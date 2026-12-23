import React from 'react';
import { useTranslation } from 'react-i18next'
import Box from '@mui/material/Box'
import CircularProgress from '@mui/material/CircularProgress'

const PageLoading = () => {
  const { t } = useTranslation()
  return (
    <Box sx={{display: 'flex', justifyContent: 'center', padding: 4}}>
      <CircularProgress aria-label={t('common.loading')} />
    </Box>
  )
}

export default PageLoading;
